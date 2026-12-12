from concurrent.futures import ThreadPoolExecutor
import time
import uuid
from typing import Any

from app.ai.workflow_planner.planner import WorkflowPlanner
from app.core.config import Settings, get_settings
from app.execution.approval_manager import ApprovalManager
from app.execution.dependency_manager import DependencyManager, RuntimeMappingError
from app.execution.dispatcher import ExecutionDispatcher
from app.execution.idempotency import IdempotencyManager
from app.execution.policies import (
    ExecutionSecurityError,
    ensure_local_execution_policy,
)
from app.execution.repository import ExecutionRepository
from app.execution.retry_manager import NonRetryableExecutionError, RetryManager
from app.execution.scheduler import ExecutionScheduler
from app.execution.state_manager import ExecutionStatus, StepStatus
from app.schemas.workflow import DetailedWorkflowPlan, WorkflowPlanDraftInput


class WorkflowExecutionEngine:
    """Deterministic DAG workflow orchestrator supporting sync, parallel, retry, cancel & approval pause."""

    def __init__(
        self,
        *,
        repository: ExecutionRepository,
        dispatcher: ExecutionDispatcher | None = None,
        scheduler: ExecutionScheduler | None = None,
        settings: Settings | None = None,
        planner: WorkflowPlanner | None = None,
    ) -> None:
        self._repo = repository
        self._settings = settings or get_settings()
        self._dispatcher = dispatcher or ExecutionDispatcher(settings=self._settings)
        self._scheduler = scheduler or ExecutionScheduler(settings=self._settings)
        self._planner = planner or WorkflowPlanner(settings=self._settings)
        self._idempotency = IdempotencyManager(db=repository._db)

    def create_workflow_from_plan(
        self,
        *,
        plan: DetailedWorkflowPlan | None = None,
        draft: WorkflowPlanDraftInput | None = None,
        workspace_scope: str = "local_dev_workspace",
    ):
        """Validate & store an immutable workflow version from DetailedWorkflowPlan or draft."""
        if plan is None and draft is None:
            raise ValueError("Either 'plan' or 'draft' must be supplied.")
        if plan is None and draft is not None:
            validated = self._planner.validate_draft(draft)
            plan = validated.workflow

        assert plan is not None
        DependencyManager.validate_plan_dependencies(plan)
        return self._repo.create_workflow_with_version(
            plan=plan,
            workspace_scope=workspace_scope,
        )

    def initialize_execution(
        self,
        *,
        workflow_identifier: str,
        input_payload: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        queued_for_worker: bool = False,
        workspace_scope: str = "local_dev_workspace",
    ) -> tuple[Any, bool]:
        """Create an authoritative DB execution record (idempotent if idempotency_key given)."""
        ensure_local_execution_policy(settings=self._settings)
        wf, ver = self._repo.resolve_workflow(
            workflow_identifier,
            workspace_scope=workspace_scope,
        )
        plan = DetailedWorkflowPlan.model_validate(ver.plan_json)
        DependencyManager.validate_plan_dependencies(plan)

        idem_rec = None
        if idempotency_key:
            is_new, rec = self._idempotency.claim_key(
                scope_type="execution_trigger",
                idempotency_key=idempotency_key,
                payload_for_digest={
                    "workflow_id": str(wf.id),
                    "version_id": str(ver.id),
                    "input_payload": input_payload or {},
                },
                workspace_scope=workspace_scope,
            )
            if not is_new and rec.execution_id is not None:
                existing_exe = self._repo.get_execution(rec.execution_id, workspace_scope=workspace_scope)
                return existing_exe, True
            idem_rec = rec

        initial_status = ExecutionStatus.QUEUED.value if queued_for_worker else ExecutionStatus.PENDING.value
        exe = self._repo.create_execution_record(
            workflow=wf,
            version=ver,
            plan=plan,
            execution_mode=self._settings.WORKFLOW_EXECUTION_MODE,
            input_payload=input_payload,
            initial_status=initial_status,
            workspace_scope=workspace_scope,
        )
        if idem_rec is not None:
            self._idempotency.complete_key(
                record_id=idem_rec.id,
                execution_id=exe.id,
                status="registered",
                response_snapshot={"execution_id": str(exe.id), "status": exe.status},
            )
        return exe, False

    def _run_step_with_retries(
        self,
        *,
        execution_id: uuid.UUID,
        step_id: str,
        tool: str,
        action: str,
        resolved_inputs: dict[str, Any],
        timeout_seconds: float,
        max_attempts: int,
        backoff_seconds: int,
        supports_retry: bool,
        is_idempotent: bool,
    ) -> dict[str, Any]:
        """Pure-worker routine running inside thread pool without cross-thread DB sharing."""
        attempts = 0
        started = time.perf_counter()
        last_error: Exception | None = None

        base_max = max_attempts if max_attempts > 1 else self._settings.WORKFLOW_MAX_RETRIES
        eff_max = min(base_max, self._settings.WORKFLOW_MAX_RETRIES) if supports_retry else 1
        eff_max = max(1, eff_max)

        while attempts < eff_max:
            attempts += 1
            try:
                res = self._dispatcher.dispatch_step(
                    tool=tool,
                    action=action,
                    arguments=resolved_inputs,
                    timeout_seconds=timeout_seconds,
                )
                return {
                    "ok": True,
                    "step_id": step_id,
                    "attempts": attempts,
                    "output": res.output,
                    "is_simulated": res.is_simulated,
                    "duration_ms": round((time.perf_counter() - started) * 1000.0, 2),
                }
            except Exception as exc:
                last_error = exc
                decision = RetryManager.evaluate_retry(
                    tool=tool,
                    is_idempotent=is_idempotent,
                    supports_retry=supports_retry,
                    attempt_count=attempts,
                    max_attempts=eff_max,
                    base_backoff_seconds=backoff_seconds,
                    error=exc,
                )
                if not decision.should_retry:
                    break
                RetryManager.sleep_backoff(decision.delay_seconds)

        category = getattr(last_error, "category", type(last_error).__name__ if last_error else "EXECUTION_ERROR")
        return {
            "ok": False,
            "step_id": step_id,
            "attempts": attempts,
            "error_message": str(last_error or "Unknown execution error"),
            "failure_category": category,
            "duration_ms": round((time.perf_counter() - started) * 1000.0, 2),
        }

    def run_execution(self, execution_id: uuid.UUID | str) -> Any:
        """Execute an initialized workflow run deterministically until terminal or paused state."""
        ensure_local_execution_policy(settings=self._settings)
        exe = self._repo.get_execution(execution_id)

        if exe.status in {
            ExecutionStatus.COMPLETED.value,
            ExecutionStatus.PARTIALLY_COMPLETED.value,
            ExecutionStatus.FAILED.value,
            ExecutionStatus.CANCELLED.value,
            ExecutionStatus.TIMED_OUT.value,
        }:
            return exe

        ver = self._repo.get_version(exe.workflow_version_id)
        plan = DetailedWorkflowPlan.model_validate(ver.plan_json)

        if exe.status in {
            ExecutionStatus.PENDING.value,
            ExecutionStatus.QUEUED.value,
            ExecutionStatus.WAITING_FOR_APPROVAL.value,
        }:
            exe = self._repo.transition_execution(
                exe.id,
                to_status=ExecutionStatus.RUNNING.value,
                message="Workflow execution started by deterministic orchestrator.",
                event_type="execution_started",
            )

        exec_started_at = time.perf_counter()
        step_by_id = {s.step_id: s for s in plan.steps}
        any_failed = False

        while True:
            # 1. Re-check cancellation and overall execution timeout cleanly before every wave
            exe = self._repo.get_execution(exe.id)
            if exe.status == ExecutionStatus.CANCELLED.value:
                for st in self._repo.list_steps(exe.id):
                    if st.status in {
                        StepStatus.PENDING.value,
                        StepStatus.READY.value,
                        StepStatus.WAITING_FOR_APPROVAL.value,
                    }:
                        self._repo.transition_step(
                            exe.id,
                            st.step_id,
                            to_status=StepStatus.CANCELLED.value,
                            message="Cancelled before step dispatch.",
                        )
                return exe

            elapsed = time.perf_counter() - exec_started_at
            if elapsed > float(self._settings.WORKFLOW_EXECUTION_TIMEOUT_SECONDS):
                for st in self._repo.list_steps(exe.id):
                    if st.status in {StepStatus.PENDING.value, StepStatus.READY.value}:
                        self._repo.transition_step(
                            exe.id,
                            st.step_id,
                            to_status=StepStatus.CANCELLED.value,
                            message="Workflow execution timeout exceeded.",
                        )
                return self._repo.transition_execution(
                    exe.id,
                    to_status=ExecutionStatus.TIMED_OUT.value,
                    failure_category="WORKFLOW_TIMEOUT",
                    error_message=f"Workflow exceeded {self._settings.WORKFLOW_EXECUTION_TIMEOUT_SECONDS}s execution timeout.",
                    message="Workflow execution timed out cleanly.",
                    event_type="execution_timed_out",
                )

            # 2. Load authoritative step statuses & completed outputs from DB
            db_steps = self._repo.list_steps(exe.id)
            step_statuses = {s.step_id: s.status for s in db_steps}
            step_outputs = {
                s.step_id: dict(s.output_data or {})
                for s in db_steps
                if s.status == StepStatus.COMPLETED.value
            }

            # 3. Handle steps previously paused at waiting_for_approval (if an approved record exists in DB)
            approval_resumed = False
            for st in db_steps:
                if st.status == StepStatus.WAITING_FOR_APPROVAL.value:
                    step_def = step_by_id[st.step_id]
                    digest = ApprovalManager.compute_action_digest(
                        workflow_version_id=str(ver.id),
                        step_id=st.step_id,
                        tool=step_def.tool.value,
                        action=step_def.action.value,
                        resolved_inputs=dict(st.resolved_inputs or {}),
                    )
                    app_rec = self._repo.get_approval_for_step(
                        execution_id=exe.id,
                        step_id=st.step_id,
                        action_digest=digest,
                    )
                    if app_rec is not None and app_rec.status == "approved" and not ApprovalManager.is_expired(app_rec.expires_at):
                        self._repo.transition_step(
                            exe.id,
                            st.step_id,
                            to_status=StepStatus.READY.value,
                            message=f"Step '{st.step_id}' resumed after verified approval decision.",
                            event_type="approval_resumed",
                        )
                        approval_resumed = True
                    elif app_rec is not None and (app_rec.status == "rejected" or ApprovalManager.is_expired(app_rec.expires_at)):
                        any_failed = True
                        self._repo.transition_step(
                            exe.id,
                            st.step_id,
                            to_status=StepStatus.FAILED.value,
                            failure_category="APPROVAL_REJECTED_OR_EXPIRED",
                            error_message="Step approval was rejected or expired.",
                            message=f"Step '{st.step_id}' halted due to {app_rec.status} approval.",
                            event_type="approval_denied",
                        )
                        approval_resumed = True
            if approval_resumed:
                db_steps = self._repo.list_steps(exe.id)
                step_statuses = {s.step_id: s.status for s in db_steps}

            # 4. Evaluate DAG readiness & conditional skips
            readiness = DependencyManager.evaluate_step_readiness(
                plan=plan,
                step_statuses=step_statuses,
                step_outputs=step_outputs,
            )

            for skip_sid, skip_reason in readiness.skip_reasons.items():
                self._repo.transition_step(
                    exe.id,
                    skip_sid,
                    to_status=StepStatus.SKIPPED.value,
                    message=skip_reason,
                    event_type="step_skipped",
                )

            if not readiness.ready_steps:
                # Re-check whether all remaining steps are terminal or paused at approval
                refreshed = self._repo.list_steps(exe.id)
                if any(s.status == StepStatus.WAITING_FOR_APPROVAL.value for s in refreshed):
                    return self._repo.transition_execution(
                        exe.id,
                        to_status=ExecutionStatus.WAITING_FOR_APPROVAL.value,
                        message="Execution paused awaiting human approval on sensitive step(s).",
                        event_type="execution_paused_for_approval",
                    )
                break

            # 5. Select concurrency-safe wave and resolve inputs, idempotency, validation & approvals
            batch = self._scheduler.select_concurrent_batch(plan=plan, ready_steps=readiness.ready_steps)
            dispatch_items: list[dict[str, Any]] = []

            for step_def in batch:
                sid = step_def.step_id
                cur_db_step = next(s for s in db_steps if s.step_id == sid)
                if cur_db_step.status == StepStatus.PENDING.value:
                    self._repo.transition_step(
                        exe.id,
                        sid,
                        to_status=StepStatus.READY.value,
                        message=f"Step '{sid}' dependencies satisfied; marked ready.",
                    )

                try:
                    resolved_args = DependencyManager.resolve_step_inputs(
                        step=step_def,
                        plan=plan,
                        step_outputs=step_outputs,
                        execution_inputs=dict(exe.input_payload or {}),
                    )
                    supports_retry, is_idempotent = self._dispatcher.validate_tool_action(
                        step_def.tool.value,
                        step_def.action.value,
                        resolved_args,
                    )
                except (RuntimeMappingError, NonRetryableExecutionError) as exc:
                    any_failed = True
                    self._repo.transition_step(
                        exe.id,
                        sid,
                        to_status=StepStatus.FAILED.value,
                        failure_category=getattr(exc, "category", "STEP_VALIDATION_ERROR"),
                        error_message=str(exc),
                        message=f"Step '{sid}' failed pre-dispatch validation: {exc}",
                        event_type="step_validation_failed",
                    )
                    continue

                # Check human approval requirement strictly BEFORE dispatch
                req_approval, app_reason = ApprovalManager.requires_human_approval(step_def)
                if req_approval:
                    digest = ApprovalManager.compute_action_digest(
                        workflow_version_id=str(ver.id),
                        step_id=sid,
                        tool=step_def.tool.value,
                        action=step_def.action.value,
                        resolved_inputs=resolved_args,
                    )
                    app_rec = self._repo.get_approval_for_step(
                        execution_id=exe.id,
                        step_id=sid,
                        action_digest=digest,
                    )
                    if app_rec is None or (app_rec.status == "pending"):
                        self._repo.upsert_approval_gate(
                            execution_id=exe.id,
                            workflow_version_id=ver.id,
                            step_id=sid,
                            action_digest=digest,
                            reason=app_reason or "Human approval required.",
                            expires_at=ApprovalManager.default_expiration(),
                        )
                        self._repo.transition_step(
                            exe.id,
                            sid,
                            to_status=StepStatus.WAITING_FOR_APPROVAL.value,
                            resolved_inputs=resolved_args,
                            message=f"Step '{sid}' paused: {app_reason}",
                            event_type="step_waiting_approval",
                        )
                        continue
                    if app_rec.status != "approved" or ApprovalManager.is_expired(app_rec.expires_at):
                        any_failed = True
                        self._repo.transition_step(
                            exe.id,
                            sid,
                            to_status=StepStatus.FAILED.value,
                            failure_category="APPROVAL_INVALID",
                            error_message="Approval is rejected, invalidated, or expired.",
                            message=f"Step '{sid}' blocked due to approval status '{app_rec.status}'.",
                            event_type="step_approval_blocked",
                        )
                        continue

                # Per-step idempotency check prevents duplicate execution across worker restarts/replays
                step_idem_key = f"{exe.id}:{sid}:{ver.id}"
                is_new_step, step_idem_rec = self._idempotency.claim_key(
                    scope_type="step_dispatch",
                    idempotency_key=step_idem_key,
                    payload_for_digest={
                        "step_id": sid,
                        "tool": step_def.tool.value,
                        "action": step_def.action.value,
                        "args": resolved_args,
                    },
                    workspace_scope=exe.workspace_scope,
                    execution_id=exe.id,
                )
                if not is_new_step and step_idem_rec.status == "completed":
                    self._repo.transition_step(
                        exe.id,
                        sid,
                        to_status=StepStatus.RUNNING.value,
                        resolved_inputs=resolved_args,
                        message=f"Reusing idempotent completed output for '{sid}'.",
                    )
                    self._repo.transition_step(
                        exe.id,
                        sid,
                        to_status=StepStatus.COMPLETED.value,
                        output_data=step_idem_rec.response_snapshot,
                        message=f"Step '{sid}' restored from idempotency record.",
                        event_type="step_idempotent_replay_skipped",
                    )
                    continue

                self._repo.transition_step(
                    exe.id,
                    sid,
                    to_status=StepStatus.RUNNING.value,
                    resolved_inputs=resolved_args,
                    attempt_count=cur_db_step.attempt_count + 1,
                    message=f"Dispatching '{step_def.tool.value}.{step_def.action.value}'.",
                    event_type="step_started",
                )
                dispatch_items.append(
                    {
                        "step": step_def,
                        "resolved_args": resolved_args,
                        "supports_retry": supports_retry,
                        "is_idempotent": is_idempotent,
                        "idem_rec_id": step_idem_rec.id,
                    }
                )

            if not dispatch_items:
                # Either validation failed or all batch items entered waiting_for_approval
                continue

            # 6. Execute approved batch concurrently (when > 1 independent step)
            outcomes: list[dict[str, Any]] = []
            max_workers = max(1, min(len(dispatch_items), self._settings.WORKFLOW_MAX_CONCURRENCY))
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futs = [
                    pool.submit(
                        self._run_step_with_retries,
                        execution_id=exe.id,
                        step_id=item["step"].step_id,
                        tool=item["step"].tool.value,
                        action=item["step"].action.value,
                        resolved_inputs=item["resolved_args"],
                        timeout_seconds=min(
                            float(item["step"].timeout_policy.timeout_seconds),
                            float(self._settings.WORKFLOW_STEP_TIMEOUT_SECONDS),
                        ),
                        max_attempts=item["step"].retry_policy.max_attempts,
                        backoff_seconds=item["step"].retry_policy.backoff_seconds,
                        supports_retry=item["supports_retry"],
                        is_idempotent=item["is_idempotent"],
                    )
                    for item in dispatch_items
                ]
                for item, fut in zip(dispatch_items, futs, strict=True):
                    res = fut.result()
                    res["idem_rec_id"] = item["idem_rec_id"]
                    outcomes.append(res)

            # 7. Persist step outcomes atomically back into PostgreSQL
            for outcome in outcomes:
                sid = outcome["step_id"]
                if outcome["ok"]:
                    self._repo.transition_step(
                        exe.id,
                        sid,
                        to_status=StepStatus.COMPLETED.value,
                        attempt_count=outcome["attempts"],
                        output_data=outcome["output"],
                        is_simulated=outcome["is_simulated"],
                        duration_ms=outcome["duration_ms"],
                        message=f"Step '{sid}' completed ({'simulated' if outcome['is_simulated'] else 'local'}).",
                        event_type="step_completed",
                    )
                    self._idempotency.complete_key(
                        record_id=outcome["idem_rec_id"],
                        execution_id=exe.id,
                        status="completed",
                        response_snapshot=outcome["output"],
                    )
                else:
                    any_failed = True
                    self._repo.transition_step(
                        exe.id,
                        sid,
                        to_status=StepStatus.FAILED.value,
                        attempt_count=outcome["attempts"],
                        error_message=outcome["error_message"],
                        failure_category=outcome["failure_category"],
                        duration_ms=outcome["duration_ms"],
                        message=f"Step '{sid}' failed after {outcome['attempts']} attempt(s): {outcome['error_message']}",
                        event_type="step_failed",
                    )
                    self._idempotency.complete_key(
                        record_id=outcome["idem_rec_id"],
                        execution_id=exe.id,
                        status="failed",
                        response_snapshot={"error": outcome["error_message"]},
                    )

        # 8. Compute authoritative terminal execution status
        final_steps = self._repo.list_steps(exe.id)
        completed_count = sum(1 for s in final_steps if s.status == StepStatus.COMPLETED.value)
        failed_count = sum(1 for s in final_steps if s.status == StepStatus.FAILED.value)
        skipped_count = sum(1 for s in final_steps if s.status == StepStatus.SKIPPED.value)
        simulated_count = sum(1 for s in final_steps if s.is_simulated and s.status == StepStatus.COMPLETED.value)

        summary = {
            "total_steps": len(final_steps),
            "completed_steps": completed_count,
            "failed_steps": failed_count,
            "skipped_steps": skipped_count,
            "simulated_steps": simulated_count,
            "external_execution_enabled": False,
        }

        if failed_count > 0 or any_failed:
            terminal = (
                ExecutionStatus.PARTIALLY_COMPLETED.value
                if completed_count > 0
                else ExecutionStatus.FAILED.value
            )
            return self._repo.transition_execution(
                exe.id,
                to_status=terminal,
                output_summary=summary,
                failure_category="STEP_FAILURE",
                error_message=f"{failed_count} workflow step(s) failed during execution.",
                message=f"Execution finished with status '{terminal}'.",
                event_type="execution_finished",
            )

        return self._repo.transition_execution(
            exe.id,
            to_status=ExecutionStatus.COMPLETED.value,
            output_summary=summary,
            message="All eligible workflow steps completed successfully.",
            event_type="execution_completed",
        )

    def cancel_execution(self, execution_id: uuid.UUID | str) -> Any:
        """Cancel a pending, queued, running, or paused execution cleanly."""
        exe = self._repo.get_execution(execution_id)
        if exe.status in {
            ExecutionStatus.COMPLETED.value,
            ExecutionStatus.PARTIALLY_COMPLETED.value,
            ExecutionStatus.FAILED.value,
            ExecutionStatus.CANCELLED.value,
            ExecutionStatus.TIMED_OUT.value,
        }:
            return exe

        exe = self._repo.transition_execution(
            exe.id,
            to_status=ExecutionStatus.CANCELLED.value,
            message="Execution cancelled via API request.",
            event_type="execution_cancelled",
        )
        for st in self._repo.list_steps(exe.id):
            if st.status in {
                StepStatus.PENDING.value,
                StepStatus.READY.value,
                StepStatus.WAITING_FOR_APPROVAL.value,
            }:
                self._repo.transition_step(
                    exe.id,
                    st.step_id,
                    to_status=StepStatus.CANCELLED.value,
                    message="Cancelled because parent execution was cancelled.",
                )
        return exe
