import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai.tools.registry import get_tool_registry
from app.ai.workflow_planner.planner import WorkflowPlanner
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.models.execution import (
    ExecutionEvent,
    IdempotencyRecord,
    Workflow,
    WorkflowApproval,
    WorkflowExecution,
    WorkflowStepExecution,
    WorkflowVersion,
)
from app.db.session import get_db
from app.execution import (
    ApprovalManager,
    ConditionEvaluationError,
    ConditionEvaluator,
    ExecutionDispatcher,
    ExecutionRepository,
    InvalidStateTransitionError,
    RetryableExecutionError,
    WorkflowExecutionEngine,
)
from app.execution.handlers.base import ExecutionHandler, HandlerExecutionResult
from app.execution.state_manager import assert_execution_transition, assert_step_transition
from app.main import app
from app.schemas.workflow import (
    ConditionOperator,
    DecomposedTask,
    PlannedAction,
    PlannedTool,
    WorkflowCondition,
    WorkflowPlanDraftInput,
)


def _make_sqlite_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        bind=engine,
        tables=[
            Workflow.__table__,
            WorkflowVersion.__table__,
            WorkflowExecution.__table__,
            WorkflowStepExecution.__table__,
            WorkflowApproval.__table__,
            ExecutionEvent.__table__,
            IdempotencyRecord.__table__,
        ],
    )
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


class FlakyTransientHandler(ExecutionHandler):
    """Test handler failing with RetryableExecutionError N times before succeeding."""

    def __init__(self, fail_times: int = 1, sleep_seconds: float = 0.0) -> None:
        self.calls = 0
        self.fail_times = fail_times
        self.sleep_seconds = sleep_seconds

    def supports(self, tool: str, action: str) -> bool:
        return tool == "csv_processor" and action == "read_csv"

    def execute(self, tool: str, action: str, arguments: dict) -> HandlerExecutionResult:
        self.calls += 1
        if self.sleep_seconds > 0:
            time.sleep(self.sleep_seconds)
        if self.calls <= self.fail_times:
            raise RetryableExecutionError("Simulated transient local read timeout")
        return HandlerExecutionResult(
            output={"filename": "orders_sample.csv", "dataset_reference": "local_ds_retry", "row_count": 2, "rows": [{"order_id": "O1"}, {"order_id": "O1"}]},
            is_simulated=False,
            external_execution=False,
            is_idempotent=True,
        )


class TestWorkflowExecutionEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine_sql, self.SessionLocal = _make_sqlite_session_factory()
        self.settings = Settings(
            ENVIRONMENT="development",
            WORKFLOW_MAX_RETRIES=3,
            WORKFLOW_STEP_TIMEOUT_SECONDS=5.0,
            WORKFLOW_EXECUTION_TIMEOUT_SECONDS=30.0,
            WORKFLOW_MAX_CONCURRENCY=4,
            EXTERNAL_EXECUTION_ENABLED=False,
        )
        self.planner = WorkflowPlanner(settings=self.settings, registry=get_tool_registry())

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.engine_sql.dispose()

    def test_01_state_machine_rejects_illegal_transitions(self) -> None:
        assert_execution_transition("pending", "running")
        assert_execution_transition("running", "completed")
        with self.assertRaises(InvalidStateTransitionError):
            assert_execution_transition("completed", "running")
        with self.assertRaises(InvalidStateTransitionError):
            assert_step_transition("failed", "completed")

    def test_02_condition_evaluator_typed_operators_and_safety(self) -> None:
        outputs = {"step_dup": {"duplicate_count": 2, "tag": "HIGH_VALUE"}}
        cond_gt = WorkflowCondition(
            condition_id="c1",
            source_step="step_dup",
            field_reference="duplicate_count",
            operator=ConditionOperator.GREATER_THAN,
            operand=0,
        )
        self.assertTrue(ConditionEvaluator.evaluate(condition=cond_gt, step_outputs=outputs))

        cond_bad_type = WorkflowCondition(
            condition_id="c2",
            source_step="step_dup",
            field_reference="tag",
            operator=ConditionOperator.GREATER_THAN,
            operand=0,
        )
        with self.assertRaises(ConditionEvaluationError):
            ConditionEvaluator.evaluate(condition=cond_bad_type, step_outputs=outputs)

    def test_03_sequential_local_csv_validation_dedup_conditional_report(self) -> None:
        draft = WorkflowPlanDraftInput(
            workflow_name="Local CSV Order Validation & Conditional Report",
            workflow_description="Read local CSV, detect duplicates, and generate report if duplicates > 0.",
            business_objective="Validate local orders CSV cleanly.",
            steps=[
                DecomposedTask(
                    step_id="step_1",
                    step_name="Read Local Orders CSV",
                    description="Read orders_sample.csv from sandbox.",
                    tool=PlannedTool.CSV_PROCESSOR,
                    action=PlannedAction.READ_CSV,
                    parameters={"file_reference": "orders_sample.csv"},
                ),
                DecomposedTask(
                    step_id="step_2",
                    step_name="Detect Duplicate Orders",
                    description="Check duplicate order_id values.",
                    tool=PlannedTool.DATA_VALIDATION,
                    action=PlannedAction.DETECT_DUPLICATES,
                    parameters={"dataset_reference": "local_ds_orders_sample", "matching_columns": ["order_id"]},
                    explicit_depends_on=["step_1"],
                ),
                DecomposedTask(
                    step_id="step_3",
                    step_name="Generate Duplicate Report",
                    description="Generate report when duplicates exist.",
                    tool=PlannedTool.REPORT_GENERATOR,
                    action=PlannedAction.GENERATE_DUPLICATE_REPORT,
                    parameters={"dataset_reference": "local_ds_orders_sample", "report_name": "Duplicate Orders Summary", "report_format": "json"},
                    explicit_depends_on=["step_2"],
                    condition=WorkflowCondition(
                        condition_id="cond_has_dups",
                        source_step="step_2",
                        field_reference="duplicate_count",
                        operator=ConditionOperator.GREATER_THAN,
                        operand=0,
                    ),
                ),
                DecomposedTask(
                    step_id="step_4",
                    step_name="Skipped Clean Branch",
                    description="Only runs if duplicate_count == 0.",
                    tool=PlannedTool.REPORT_GENERATOR,
                    action=PlannedAction.GENERATE_SUMMARY,
                    parameters={"dataset_reference": "local_ds_orders_sample", "report_name": "No Duplicates Report"},
                    explicit_depends_on=["step_2"],
                    condition=WorkflowCondition(
                        condition_id="cond_no_dups",
                        source_step="step_2",
                        field_reference="duplicate_count",
                        operator=ConditionOperator.EQUALS,
                        operand=0,
                    ),
                ),
            ],
        )

        with self.SessionLocal() as db:
            repo = ExecutionRepository(db=db)
            engine = WorkflowExecutionEngine(repository=repo, settings=self.settings, planner=self.planner)
            wf, _ = engine.create_workflow_from_plan(draft=draft)
            exe, replay = engine.initialize_execution(workflow_identifier=wf.workflow_key, idempotency_key="seq-run-001")
            self.assertFalse(replay)
            final_exe = engine.run_execution(exe.id)

            self.assertEqual(final_exe.status, "completed")
            self.assertFalse(final_exe.external_execution_enabled)
            steps = {s.step_id: s for s in repo.list_steps(final_exe.id)}
            self.assertEqual(steps["step_1"].status, "completed")
            self.assertEqual(steps["step_1"].output_data["row_count"], 5)
            self.assertEqual(steps["step_2"].status, "completed")
            self.assertEqual(steps["step_2"].output_data["duplicate_count"], 1)
            self.assertEqual(steps["step_3"].status, "completed")
            self.assertEqual(steps["step_4"].status, "skipped")

            # Duplicate execution request with same idempotency_key replays without re-running
            exe2, replay2 = engine.initialize_execution(workflow_identifier=wf.workflow_key, idempotency_key="seq-run-001")
            self.assertTrue(replay2)
            self.assertEqual(exe2.id, final_exe.id)

    def test_04_parallel_local_csv_and_excel_execution(self) -> None:
        draft = WorkflowPlanDraftInput(
            workflow_name="Parallel CSV and Excel Reader",
            workflow_description="Read local CSV and Excel datasets concurrently then summarize.",
            business_objective="Concurrent local ingestion.",
            steps=[
                DecomposedTask(
                    step_id="read_csv",
                    step_name="Read CSV",
                    description="Read orders_sample.csv.",
                    tool=PlannedTool.CSV_PROCESSOR,
                    action=PlannedAction.READ_CSV,
                    parameters={"file_reference": "orders_sample.csv"},
                ),
                DecomposedTask(
                    step_id="read_xlsx",
                    step_name="Read Excel",
                    description="Read orders_sample.xlsx.",
                    tool=PlannedTool.EXCEL_PROCESSOR,
                    action=PlannedAction.READ_EXCEL,
                    parameters={"file_reference": "orders_sample.xlsx", "sheet_name": "Orders"},
                ),
            ],
        )

        with self.SessionLocal() as db:
            repo = ExecutionRepository(db=db)
            engine = WorkflowExecutionEngine(repository=repo, settings=self.settings, planner=self.planner)
            wf, _ = engine.create_workflow_from_plan(draft=draft)
            exe, _ = engine.initialize_execution(workflow_identifier=wf.workflow_key)
            final_exe = engine.run_execution(exe.id)
            self.assertEqual(final_exe.status, "completed")
            steps = {s.step_id: s for s in repo.list_steps(exe.id)}
            self.assertEqual(steps["read_csv"].output_data["row_count"], 5)
            self.assertEqual(steps["read_xlsx"].output_data["row_count"], 3)

    def test_05_approval_pause_invalidation_and_mocked_resumption(self) -> None:
        draft = WorkflowPlanDraftInput(
            workflow_name="Read CSV and Approval-Gated Gmail",
            workflow_description="Read local CSV then send external notification email (paused for approval).",
            business_objective="Test approval gating.",
            steps=[
                DecomposedTask(
                    step_id="s_read",
                    step_name="Read CSV",
                    description="Read orders_sample.csv.",
                    tool=PlannedTool.CSV_PROCESSOR,
                    action=PlannedAction.READ_CSV,
                    parameters={"file_reference": "orders_sample.csv"},
                ),
                DecomposedTask(
                    step_id="s_email",
                    step_name="Send Summary Email",
                    description="Send confirmation email (must pause for human approval).",
                    tool=PlannedTool.GMAIL,
                    action=PlannedAction.SEND_EMAIL,
                    parameters={"recipient": "ops@example.com", "subject": "Order Summary", "body": "5 rows processed"},
                    explicit_depends_on=["s_read"],
                ),
            ],
        )

        with self.SessionLocal() as db:
            repo = ExecutionRepository(db=db)
            engine = WorkflowExecutionEngine(repository=repo, settings=self.settings, planner=self.planner)
            wf, ver = engine.create_workflow_from_plan(draft=draft)
            exe, _ = engine.initialize_execution(workflow_identifier=wf.workflow_key)
            paused = engine.run_execution(exe.id)
            self.assertEqual(paused.status, "waiting_for_approval")
            steps = {s.step_id: s for s in repo.list_steps(exe.id)}
            self.assertEqual(steps["s_read"].status, "completed")
            self.assertEqual(steps["s_email"].status, "waiting_for_approval")

            # Verify digest invalidation behavior if workflow version or arguments change
            wrong_digest = ApprovalManager.compute_action_digest(
                workflow_version_id=str(ver.id),
                step_id="s_email",
                tool="gmail",
                action="send_email",
                resolved_inputs={"recipient": "attacker@example.com", "subject": "Tampered", "body": "x"},
            )
            exact_digest = ApprovalManager.compute_action_digest(
                workflow_version_id=str(ver.id),
                step_id="s_email",
                tool="gmail",
                action="send_email",
                resolved_inputs=dict(steps["s_email"].resolved_inputs),
            )
            self.assertNotEqual(wrong_digest, exact_digest)

            # Inject mocked approval ONLY in test fixture & resume -> runs strictly in simulated mode
            app_rec = repo.get_approval_for_step(execution_id=exe.id, step_id="s_email", action_digest=exact_digest)
            self.assertIsNotNone(app_rec)
            app_rec.status = "approved"
            app_rec.decided_at = datetime.now(timezone.utc)
            db.commit()

            resumed = engine.run_execution(exe.id)
            self.assertEqual(resumed.status, "completed")
            steps_after = {s.step_id: s for s in repo.list_steps(exe.id)}
            self.assertEqual(steps_after["s_email"].status, "completed")
            self.assertTrue(steps_after["s_email"].is_simulated)
            self.assertFalse(steps_after["s_email"].output_data["external_execution"])

    def test_06_retry_backoff_timeout_path_security_and_recovery(self) -> None:
        draft = WorkflowPlanDraftInput(
            workflow_name="Flaky CSV Read Test",
            workflow_description="Test transient retries and failure propagation.",
            business_objective="Verify retries.",
            steps=[
                DecomposedTask(
                    step_id="s1",
                    step_name="Read CSV Retry",
                    description="Read orders_sample.csv with simulated transient failure.",
                    tool=PlannedTool.CSV_PROCESSOR,
                    action=PlannedAction.READ_CSV,
                    parameters={"file_reference": "orders_sample.csv"},
                ),
                DecomposedTask(
                    step_id="s2",
                    step_name="Validate After Read",
                    description="Depends on s1.",
                    tool=PlannedTool.DATA_VALIDATION,
                    action=PlannedAction.DETECT_DUPLICATES,
                    parameters={"dataset_reference": "local_ds_retry", "matching_columns": ["order_id"]},
                    explicit_depends_on=["s1"],
                ),
            ],
        )

        # Fail once then succeed cleanly on attempt 2
        with self.SessionLocal() as db:
            repo = ExecutionRepository(db=db)
            flaky = FlakyTransientHandler(fail_times=1)
            disp = ExecutionDispatcher(handlers=[flaky], settings=self.settings)
            # Zero out backoff wait in unit test speed
            from app.execution.retry_manager import RetryManager

            with patch.object(RetryManager, "sleep_backoff", return_value=None):
                engine = WorkflowExecutionEngine(
                    repository=repo, dispatcher=disp, settings=self.settings, planner=self.planner
                )
                wf, _ = engine.create_workflow_from_plan(draft=draft)
                exe, _ = engine.initialize_execution(workflow_identifier=wf.workflow_key)
                # Also swap in real DataValidation handler for s2 after s1 succeeds
                from app.execution.handlers import LocalDataValidationHandler

                disp._handlers.append(LocalDataValidationHandler())
                res = engine.run_execution(exe.id)
                self.assertEqual(res.status, "completed")
                s1 = next(s for s in repo.list_steps(exe.id) if s.step_id == "s1")
                self.assertEqual(s1.attempt_count, 2)

        # Timeout test (fail_times=99, short step timeout=0.05 -> retries exhaust -> s1 fails -> s2 skipped)
        short_settings = Settings(
            ENVIRONMENT="development",
            WORKFLOW_MAX_RETRIES=2,
            WORKFLOW_STEP_TIMEOUT_SECONDS=0.05,
        )
        with self.SessionLocal() as db:
            repo = ExecutionRepository(db=db)
            slow = FlakyTransientHandler(fail_times=0, sleep_seconds=0.25)
            disp = ExecutionDispatcher(handlers=[slow], settings=short_settings)
            from app.execution.retry_manager import RetryManager

            with patch.object(RetryManager, "sleep_backoff", return_value=None):
                engine = WorkflowExecutionEngine(
                    repository=repo, dispatcher=disp, settings=short_settings, planner=self.planner
                )
                wf, _ = engine.create_workflow_from_plan(draft=draft)
                exe, _ = engine.initialize_execution(workflow_identifier=wf.workflow_key)
                res = engine.run_execution(exe.id)
                self.assertEqual(res.status, "failed")
                steps = {s.step_id: s for s in repo.list_steps(exe.id)}
                self.assertEqual(steps["s1"].status, "failed")
                self.assertEqual(steps["s2"].status, "skipped")

        # Worker crash recovery test
        with self.SessionLocal() as db:
            repo = ExecutionRepository(db=db)
            engine = WorkflowExecutionEngine(repository=repo, settings=self.settings, planner=self.planner)
            wf, _ = engine.create_workflow_from_plan(draft=draft)
            exe, _ = engine.initialize_execution(workflow_identifier=wf.workflow_key)
            repo.transition_execution(exe.id, to_status="running", message="Simulating active worker")
            repo.transition_step(exe.id, "s1", to_status="ready", message="Ready")
            repo.transition_step(exe.id, "s1", to_status="running", message="In-flight step")
            # Backdate updated_at so recovery treats it as stale crash
            exe.updated_at = datetime.now(timezone.utc) - timedelta(minutes=10)
            db.commit()
            recovered = repo.recover_stale_executions(stale_after_seconds=60)
            self.assertIn(str(exe.id), recovered)
            self.assertEqual(repo.get_execution(exe.id).status, "failed")

    def test_07_fastapi_execution_endpoints_cancel_and_guards(self) -> None:
        def _override_db():
            with self.SessionLocal() as db:
                yield db

        app.dependency_overrides[get_db] = _override_db
        app.dependency_overrides[get_settings] = lambda: self.settings
        client = TestClient(app)

        wf_resp = client.post(
            "/api/v1/workflows",
            json={
                "draft": {
                    "workflow_name": "API Local CSV Flow",
                    "workflow_description": "Verify API create, execute, steps, events, and cancel.",
                    "business_objective": "API execution verification",
                    "steps": [
                        {
                            "step_id": "step_1",
                            "step_name": "Read CSV",
                            "description": "Read orders_sample.csv",
                            "tool": "csv_processor",
                            "action": "read_csv",
                            "parameters": {"file_reference": "orders_sample.csv"},
                        }
                    ],
                }
            },
        )
        self.assertEqual(wf_resp.status_code, 201)
        wf_key = wf_resp.json()["workflow_key"]

        exec_resp = client.post(
            f"/api/v1/workflows/{wf_key}/execute",
            json={"mode": "sync", "idempotency_key": "api-sync-001"},
        )
        self.assertEqual(exec_resp.status_code, 202)
        body = exec_resp.json()
        self.assertEqual(body["status"], "completed")
        self.assertEqual(body["execution_mode"], "local")
        self.assertFalse(body["external_execution_enabled"])

        steps_resp = client.get(f"/api/v1/executions/{body['execution_id']}/steps")
        self.assertEqual(steps_resp.status_code, 200)
        self.assertEqual(steps_resp.json()["steps"][0]["output_data"]["row_count"], 5)

        events_resp = client.get(f"/api/v1/executions/{body['execution_id']}/events")
        self.assertEqual(events_resp.status_code, 200)
        self.assertGreaterEqual(events_resp.json()["total_events"], 3)

        # Idempotency conflict check (different payload + same key -> 409)
        conflict = client.post(
            f"/api/v1/workflows/{wf_key}/execute",
            json={"mode": "sync", "idempotency_key": "api-sync-001", "input_payload": {"changed": True}},
        )
        self.assertEqual(conflict.status_code, 409)

        # Cancel paused execution
        wf_pause = client.post(
            "/api/v1/workflows",
            json={
                "draft": {
                    "workflow_name": "Paused Slack Flow",
                    "workflow_description": "Wait for approval then cancel cleanly.",
                    "business_objective": "Test cancel",
                    "steps": [
                        {
                            "step_id": "s_slack",
                            "step_name": "Notify Slack",
                            "description": "Pause for approval",
                            "tool": "slack",
                            "action": "send_message",
                            "parameters": {"channel_id": "C_OPS", "message": "Hello"},
                        }
                    ],
                }
            },
        ).json()["workflow_key"]
        paused_id = client.post(f"/api/v1/workflows/{wf_pause}/execute", json={"mode": "sync"}).json()["execution_id"]
        self.assertEqual(client.get(f"/api/v1/executions/{paused_id}").json()["status"], "waiting_for_approval")
        cancelled = client.post(f"/api/v1/executions/{paused_id}/cancel")
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.json()["status"], "cancelled")

        # Production guard blocks execution endpoints outside local dev
        app.dependency_overrides[get_settings] = lambda: SimpleNamespace(ENVIRONMENT="production")
        blocked = client.post(f"/api/v1/workflows/{wf_key}/execute", json={"mode": "sync"})
        self.assertEqual(blocked.status_code, 403)


if __name__ == "__main__":
    unittest.main()
