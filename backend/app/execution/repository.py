import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.execution import (
    ExecutionEvent,
    Workflow,
    WorkflowApproval,
    WorkflowExecution,
    WorkflowStepExecution,
    WorkflowVersion,
)
from app.execution.policies import canonical_digest
from app.execution.state_manager import (
    ExecutionStatus,
    StepStatus,
    assert_execution_transition,
    assert_step_transition,
)
from app.schemas.workflow import DetailedWorkflowPlan


class ExecutionRepositoryError(Exception):
    """Repository/persistence error with HTTP status mapping."""

    def __init__(self, code: str, message: str, status_code: int = 404) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class ExecutionRepository:
    """Authoritative PostgreSQL persistence layer for workflows, versions, runs, steps, and events."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_workflow_with_version(
        self,
        *,
        plan: DetailedWorkflowPlan,
        workspace_scope: str = "local_dev_workspace",
        owner_label: str = "local_dev_user",
    ) -> tuple[Workflow, WorkflowVersion]:
        wf_key = f"wf_{uuid.uuid4().hex[:12]}"
        wf = Workflow(
            workflow_key=wf_key,
            name=plan.workflow_name,
            description=plan.workflow_description,
            business_objective=plan.business_objective,
            workspace_scope=workspace_scope,
            owner_label=owner_label,
            latest_version_number=1,
        )
        self._db.add(wf)
        self._db.flush()

        plan_dict = plan.model_dump(mode="json")
        plan_dict["workflow_id"] = wf_key
        digest = canonical_digest(plan_dict)

        ver = WorkflowVersion(
            workflow_id=wf.id,
            version_number=1,
            schema_version=plan.schema_version,
            plan_json=plan_dict,
            plan_digest=digest,
        )
        self._db.add(ver)
        self._db.commit()
        self._db.refresh(wf)
        self._db.refresh(ver)
        return wf, ver

    def resolve_workflow(
        self,
        workflow_identifier: str,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> tuple[Workflow, WorkflowVersion]:
        clean = (workflow_identifier or "").strip()
        wf: Workflow | None = None
        try:
            wf_uuid = uuid.UUID(clean)
            wf = self._db.execute(
                select(Workflow).where(
                    Workflow.id == wf_uuid,
                    Workflow.workspace_scope == workspace_scope,
                    Workflow.is_active.is_(True),
                )
            ).scalar_one_or_none()
        except ValueError:
            wf = self._db.execute(
                select(Workflow).where(
                    Workflow.workflow_key == clean,
                    Workflow.workspace_scope == workspace_scope,
                    Workflow.is_active.is_(True),
                )
            ).scalar_one_or_none()

        if wf is None:
            raise ExecutionRepositoryError(
                "WORKFLOW_NOT_FOUND",
                f"Workflow '{clean}' was not found in this workspace.",
                404,
            )

        ver = self._db.execute(
            select(WorkflowVersion).where(
                WorkflowVersion.workflow_id == wf.id,
                WorkflowVersion.version_number == wf.latest_version_number,
            )
        ).scalar_one_or_none()
        if ver is None:
            raise ExecutionRepositoryError("WORKFLOW_VERSION_MISSING", "Latest workflow version missing.", 500)
        return wf, ver

    def list_workflows(self, *, workspace_scope: str = "local_dev_workspace") -> list[Workflow]:
        return list(
            self._db.execute(
                select(Workflow)
                .where(Workflow.workspace_scope == workspace_scope, Workflow.is_active.is_(True))
                .order_by(Workflow.created_at.desc())
            )
            .scalars()
            .all()
        )

    def create_execution_record(
        self,
        *,
        workflow: Workflow,
        version: WorkflowVersion,
        plan: DetailedWorkflowPlan,
        execution_mode: str = "local",
        input_payload: dict[str, Any] | None = None,
        initial_status: str = ExecutionStatus.PENDING.value,
        workspace_scope: str = "local_dev_workspace",
        owner_label: str = "local_dev_user",
    ) -> WorkflowExecution:
        now = datetime.now(timezone.utc)
        exe = WorkflowExecution(
            workflow_id=workflow.id,
            workflow_version_id=version.id,
            workspace_scope=workspace_scope,
            owner_label=owner_label,
            status=initial_status,
            execution_mode=execution_mode,
            external_execution_enabled=False,
            input_payload=input_payload or {},
            queued_at=now if initial_status == ExecutionStatus.QUEUED.value else None,
        )
        self._db.add(exe)
        self._db.flush()

        for step in plan.steps:
            step_rec = WorkflowStepExecution(
                execution_id=exe.id,
                step_id=step.step_id,
                step_name=step.step_name,
                tool=step.tool.value,
                action=step.action.value,
                status=StepStatus.PENDING.value,
                depends_on=list(step.depends_on),
                max_attempts=step.retry_policy.max_attempts,
            )
            self._db.add(step_rec)

        self._db.add(
            ExecutionEvent(
                execution_id=exe.id,
                event_type="execution_created",
                from_status=None,
                to_status=initial_status,
                message=f"Execution initialized for workflow '{workflow.workflow_key}' v{version.version_number}.",
                metadata_json={"execution_mode": execution_mode, "step_count": len(plan.steps)},
            )
        )
        self._db.commit()
        self._db.refresh(exe)
        return exe

    def get_execution(
        self,
        execution_id: str | uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> WorkflowExecution:
        try:
            exe_uuid = execution_id if isinstance(execution_id, uuid.UUID) else uuid.UUID(str(execution_id).strip())
        except ValueError as exc:
            raise ExecutionRepositoryError("INVALID_EXECUTION_ID", "Execution ID must be a valid UUID.", 422) from exc

        exe = self._db.execute(
            select(WorkflowExecution).where(
                WorkflowExecution.id == exe_uuid,
                WorkflowExecution.workspace_scope == workspace_scope,
            )
        ).scalar_one_or_none()
        if exe is None:
            raise ExecutionRepositoryError("EXECUTION_NOT_FOUND", "Execution not found in this workspace.", 404)
        return exe

    def get_version(self, version_id: uuid.UUID) -> WorkflowVersion:
        ver = self._db.get(WorkflowVersion, version_id)
        if ver is None:
            raise ExecutionRepositoryError("WORKFLOW_VERSION_MISSING", "Workflow version not found.", 404)
        return ver

    def list_steps(self, execution_id: uuid.UUID) -> list[WorkflowStepExecution]:
        return list(
            self._db.execute(
                select(WorkflowStepExecution)
                .where(WorkflowStepExecution.execution_id == execution_id)
                .order_by(WorkflowStepExecution.created_at.asc())
            )
            .scalars()
            .all()
        )

    def list_events(self, execution_id: uuid.UUID) -> list[ExecutionEvent]:
        return list(
            self._db.execute(
                select(ExecutionEvent)
                .where(ExecutionEvent.execution_id == execution_id)
                .order_by(ExecutionEvent.created_at.asc())
            )
            .scalars()
            .all()
        )

    def transition_execution(
        self,
        execution_id: uuid.UUID,
        *,
        to_status: str,
        message: str,
        event_type: str = "execution_transition",
        error_message: str | None = None,
        failure_category: str | None = None,
        output_summary: dict[str, Any] | None = None,
        celery_task_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> WorkflowExecution:
        exe = self._db.execute(
            select(WorkflowExecution).where(WorkflowExecution.id == execution_id).with_for_update()
        ).scalar_one()

        from_status = exe.status
        assert_execution_transition(from_status, to_status)
        exe.status = to_status
        now = datetime.now(timezone.utc)

        if celery_task_id is not None:
            exe.celery_task_id = celery_task_id
        if to_status == ExecutionStatus.QUEUED.value and exe.queued_at is None:
            exe.queued_at = now
        if to_status == ExecutionStatus.RUNNING.value:
            if exe.started_at is None:
                exe.started_at = now
                if exe.queued_at is not None:
                    q_at = exe.queued_at if exe.queued_at.tzinfo else exe.queued_at.replace(tzinfo=timezone.utc)
                    exe.queue_wait_ms = round((now - q_at).total_seconds() * 1000.0, 2)
        if to_status in {
            ExecutionStatus.COMPLETED.value,
            ExecutionStatus.PARTIALLY_COMPLETED.value,
            ExecutionStatus.FAILED.value,
            ExecutionStatus.CANCELLED.value,
            ExecutionStatus.TIMED_OUT.value,
        }:
            exe.completed_at = now

        if error_message is not None:
            exe.error_message = error_message[:1000]
        if failure_category is not None:
            exe.failure_category = failure_category
        if output_summary is not None:
            exe.output_summary = output_summary

        self._db.add(
            ExecutionEvent(
                execution_id=exe.id,
                event_type=event_type,
                from_status=from_status,
                to_status=to_status,
                message=message,
                metadata_json=metadata or {},
            )
        )
        self._db.commit()
        self._db.refresh(exe)
        return exe

    def transition_step(
        self,
        execution_id: uuid.UUID,
        step_id: str,
        *,
        to_status: str,
        message: str,
        event_type: str = "step_transition",
        attempt_count: int | None = None,
        resolved_inputs: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        is_simulated: bool | None = None,
        error_message: str | None = None,
        failure_category: str | None = None,
        duration_ms: float | None = None,
    ) -> WorkflowStepExecution:
        step = self._db.execute(
            select(WorkflowStepExecution)
            .where(
                WorkflowStepExecution.execution_id == execution_id,
                WorkflowStepExecution.step_id == step_id,
            )
            .with_for_update()
        ).scalar_one()

        from_status = step.status
        assert_step_transition(from_status, to_status)
        step.status = to_status
        now = datetime.now(timezone.utc)

        if to_status == StepStatus.RUNNING.value and step.started_at is None:
            step.started_at = now
        if to_status in {
            StepStatus.COMPLETED.value,
            StepStatus.FAILED.value,
            StepStatus.SKIPPED.value,
            StepStatus.CANCELLED.value,
        }:
            step.completed_at = now

        if attempt_count is not None:
            step.attempt_count = attempt_count
        if resolved_inputs is not None:
            step.resolved_inputs = resolved_inputs
        if output_data is not None:
            step.output_data = output_data
        if is_simulated is not None:
            step.is_simulated = is_simulated
        if error_message is not None:
            step.error_message = error_message[:1000]
        if failure_category is not None:
            step.failure_category = failure_category
        if duration_ms is not None:
            step.duration_ms = duration_ms

        self._db.add(
            ExecutionEvent(
                execution_id=execution_id,
                step_id=step_id,
                event_type=event_type,
                from_status=from_status,
                to_status=to_status,
                message=message,
                metadata_json={"attempt_count": step.attempt_count},
            )
        )
        self._db.commit()
        self._db.refresh(step)
        return step

    def upsert_approval_gate(
        self,
        *,
        execution_id: uuid.UUID,
        workflow_version_id: uuid.UUID,
        step_id: str,
        action_digest: str,
        reason: str,
        expires_at: datetime,
    ) -> WorkflowApproval:
        # Invalidate any older approvals for this step with a different digest/version
        older = self._db.execute(
            select(WorkflowApproval).where(
                WorkflowApproval.execution_id == execution_id,
                WorkflowApproval.step_id == step_id,
                WorkflowApproval.action_digest != action_digest,
                WorkflowApproval.status.in_(["pending", "approved"]),
            )
        ).scalars().all()
        for old_rec in older:
            old_rec.status = "invalidated"

        existing = self._db.execute(
            select(WorkflowApproval).where(
                WorkflowApproval.execution_id == execution_id,
                WorkflowApproval.step_id == step_id,
                WorkflowApproval.action_digest == action_digest,
            )
        ).scalar_one_or_none()
        if existing is not None:
            self._db.commit()
            return existing

        rec = WorkflowApproval(
            execution_id=execution_id,
            workflow_version_id=workflow_version_id,
            step_id=step_id,
            action_digest=action_digest,
            status="pending",
            reason=reason,
            expires_at=expires_at,
        )
        self._db.add(rec)
        self._db.commit()
        self._db.refresh(rec)
        return rec

    def get_approval_for_step(
        self,
        *,
        execution_id: uuid.UUID,
        step_id: str,
        action_digest: str,
    ) -> WorkflowApproval | None:
        return self._db.execute(
            select(WorkflowApproval).where(
                WorkflowApproval.execution_id == execution_id,
                WorkflowApproval.step_id == step_id,
                WorkflowApproval.action_digest == action_digest,
            )
        ).scalar_one_or_none()

    def recover_stale_executions(self, *, stale_after_seconds: int = 120) -> list[str]:
        """Mark stale crashed RUNNING executions safely so interrupted work is never silently lost."""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=stale_after_seconds)
        stale_execs = self._db.execute(
            select(WorkflowExecution).where(WorkflowExecution.status == ExecutionStatus.RUNNING.value)
        ).scalars().all()

        recovered_ids: list[str] = []
        for exe in stale_execs:
            ref = exe.updated_at or exe.started_at or exe.created_at
            if ref and ref.tzinfo is None:
                ref = ref.replace(tzinfo=timezone.utc)
            if ref and ref <= cutoff:
                # Re-verify running steps: mark interrupted running steps failed (never replay non-idempotent external calls blindly)
                steps = self.list_steps(exe.id)
                for s in steps:
                    if s.status in {StepStatus.RUNNING.value, StepStatus.RETRYING.value}:
                        self.transition_step(
                            exe.id,
                            s.step_id,
                            to_status=StepStatus.FAILED.value,
                            failure_category="WORKER_INTERRUPTED",
                            error_message="Execution worker was interrupted while step was in progress; manual review required.",
                            message=f"Recovery marked interrupted step '{s.step_id}' as failed (no blind replay).",
                            event_type="recovery_step_failed",
                        )
                self.transition_execution(
                    exe.id,
                    to_status=ExecutionStatus.FAILED.value,
                    failure_category="EXECUTION_RECOVERY",
                    error_message="Interrupted execution detected on recovery; halted safely to avoid duplicate side effects.",
                    message="Execution halted by crash-recovery handler.",
                    event_type="recovery_execution_halted",
                )
                recovered_ids.append(str(exe.id))
        return recovered_ids
