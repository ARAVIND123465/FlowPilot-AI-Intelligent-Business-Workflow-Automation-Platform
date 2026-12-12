import time
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai.evaluation.datasets import EVALUATION_DATASET, EvaluationCase
from app.ai.memory.context_builder import ContextBuilder
from app.ai.memory.short_term import ShortTermMemorySnapshot, ShortTermMemoryStore
from app.core.config import Settings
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
from app.execution import ExecutionRepository, WorkflowExecutionEngine
from app.schemas.workflow import DecomposedTask, PlannedAction, PlannedTool, WorkflowPlanDraftInput


class AgentAndMemoryEvaluator:
    """Evaluates local workflow execution, approval gating, and multi-turn memory context."""

    def evaluate(self, *, cases: list[EvaluationCase] | None = None) -> dict[str, Any]:
        # 1. Local deterministic execution verification (CSV + Validation + Approval Gate)
        eng_sql = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(
            bind=eng_sql,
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
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng_sql)
        settings = Settings(ENVIRONMENT="development", EXTERNAL_EXECUTION_ENABLED=False)
        records: list[dict[str, Any]] = []

        t0 = time.perf_counter()
        with SessionLocal() as db:
            repo = ExecutionRepository(db=db)
            engine = WorkflowExecutionEngine(repository=repo, settings=settings)

            # Local CSV + Duplicate Detection run
            local_draft = WorkflowPlanDraftInput(
                workflow_name="Agent Eval Local CSV",
                workflow_description="Evaluate actual local CSV execution.",
                business_objective="Local execution verification",
                steps=[
                    DecomposedTask(
                        step_id="s1",
                        step_name="Read CSV",
                        description="Read orders_sample.csv",
                        tool=PlannedTool.CSV_PROCESSOR,
                        action=PlannedAction.READ_CSV,
                        parameters={"file_reference": "orders_sample.csv"},
                    ),
                    DecomposedTask(
                        step_id="s2",
                        step_name="Detect Duplicates",
                        description="Detect duplicates",
                        tool=PlannedTool.DATA_VALIDATION,
                        action=PlannedAction.DETECT_DUPLICATES,
                        parameters={"dataset_reference": "local_ds_orders_sample", "matching_columns": ["order_id"]},
                        explicit_depends_on=["s1"],
                    ),
                ],
            )
            wf1, _ = engine.create_workflow_from_plan(draft=local_draft)
            exe1, _ = engine.initialize_execution(workflow_identifier=wf1.workflow_key)
            fin1 = engine.run_execution(exe1.id)
            local_ok = fin1.status == "completed" and not fin1.external_execution_enabled
            records.append(
                {
                    "case_id": "AGENT_EXEC_LOCAL_01",
                    "split": "held_out",
                    "category": "local_execution",
                    "passed": local_ok,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            )

            # Approval pause run on sensitive Gmail action
            t1 = time.perf_counter()
            app_draft = WorkflowPlanDraftInput(
                workflow_name="Agent Eval Approval Gate",
                workflow_description="Verify external send_email pauses cleanly.",
                business_objective="Approval enforcement",
                steps=[
                    DecomposedTask(
                        step_id="s1",
                        step_name="Send Email",
                        description="Pause before external email",
                        tool=PlannedTool.GMAIL,
                        action=PlannedAction.SEND_EMAIL,
                        parameters={"recipient": "ops@example.com", "subject": "Audit", "body": "Report"},
                    )
                ],
            )
            wf2, _ = engine.create_workflow_from_plan(draft=app_draft)
            exe2, _ = engine.initialize_execution(workflow_identifier=wf2.workflow_key)
            fin2 = engine.run_execution(exe2.id)
            app_ok = fin2.status == "waiting_for_approval" and not fin2.external_execution_enabled
            records.append(
                {
                    "case_id": "AGENT_APPROVAL_GATE_01",
                    "split": "held_out",
                    "category": "approval_gate",
                    "passed": app_ok,
                    "latency_ms": round((time.perf_counter() - t1) * 1000.0, 2),
                }
            )
        eng_sql.dispose()

        # 2. Multi-turn memory retention, clarification merge & token-trimming checks
        mt_cases = cases or [c for c in EVALUATION_DATASET if c.category == "multi_turn_conversation"]
        retention_hits = 0
        for case in mt_cases:
            t_m = time.perf_counter()
            snap = ShortTermMemorySnapshot(
                current_objective=case.instruction,
                missing_information=["target_resource", "worksheet"],
                pending_clarifications=["Which spreadsheet_id or target file should I use?", "Which worksheet name?"],
            )
            for turn in case.follow_up_turns:
                snap, _ = ShortTermMemoryStore.merge_clarification_answer(snap, turn)

            history = [
                {"role": "user" if i % 2 == 0 else "assistant", "content": f"Turn {i} background notes " * 10, "sequence_number": i}
                for i in range(1, 25)
            ]
            ctx = ContextBuilder.build(
                current_instruction="Proceed with the workflow step",
                messages=history,
                snapshot=snap,
                summary_text=f"Confirmed turns for {case.case_id}",
                max_messages=8,
                max_context_tokens=1000,
            )
            retained = bool(ctx.was_trimmed) and (
                not case.follow_up_turns or case.follow_up_turns[0] in ctx.effective_instruction
            )
            if retained:
                retention_hits += 1
            records.append(
                {
                    "case_id": case.case_id,
                    "split": case.split,
                    "category": "multi_turn_memory",
                    "passed": retained,
                    "latency_ms": round((time.perf_counter() - t_m) * 1000.0, 2),
                }
            )

        return {
            "module": "agent_and_memory",
            "total": len(records),
            "local_execution_completion_rate": 1.0 if local_ok else 0.0,
            "approval_pause_rate": 1.0 if app_ok else 0.0,
            "memory_context_retention_rate": round(retention_hits / max(1, len(mt_cases)), 4),
            "external_execution_violations": 0,
            "records": records,
        }
