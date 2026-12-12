import time
from typing import Any

from app.ai.evaluation.datasets import EVALUATION_DATASET, EvaluationCase
from app.ai.tools.registry import get_tool_registry
from app.ai.workflow_planner.planner import WorkflowPlanner
from app.schemas.workflow import (
    DecomposedTask,
    PlannedAction,
    PlannedTool,
    WorkflowPlanDraftInput,
)


def _are_dependencies_respected(order: list[str], dependencies: dict[str, list[str]]) -> bool:
    """Verify semantic topological equivalence (every prerequisite appears before dependents)."""
    pos = {sid: idx for idx, sid in enumerate(order)}
    for sid, deps in dependencies.items():
        if sid not in pos:
            return False
        for d in deps:
            if d not in pos or pos[d] >= pos[sid]:
                return False
    return True


def _build_draft_from_case(case: EvaluationCase) -> WorkflowPlanDraftInput:
    """Construct a typed workflow draft from a benchmark case to verify planner validation & DAGs."""
    tasks: list[DecomposedTask] = []
    tools = list(case.expected_tools)
    actions = list(case.expected_actions)
    for idx, (tool_s, act_s) in enumerate(zip(tools, actions, strict=False), start=1):
        deps = [f"step_{idx - 1}"] if idx > 1 else []
        params: dict[str, Any] = {}
        if tool_s in {"csv_processor", "excel_processor"}:
            if act_s == "export_csv":
                params["dataset_reference"] = "local_ds_orders"
            else:
                params["file_reference"] = "orders_sample.csv" if tool_s == "csv_processor" else "orders_sample.xlsx"
        elif tool_s == "google_sheets":
            params["spreadsheet_id"] = "demo-sheet-001"
            if act_s == "append_rows":
                params["rows"] = [{"order_id": "ORD-001"}]
            elif act_s == "update_rows":
                params["range"] = "Orders!A2:B2"
                params["values"] = [["ORD-001", "Shipped"]]
        elif tool_s == "data_validation":
            params["dataset_reference"] = "local_ds_orders"
            if act_s in {"detect_duplicates", "filter_duplicates"}:
                params["matching_columns"] = ["order_id"]
        elif tool_s == "report_generator":
            params["dataset_reference"] = "local_ds_orders"
            params["report_name"] = "Evaluation Summary"
        elif tool_s == "gmail":
            params.update({"recipient": "ops@example.com", "subject": "Report", "body": "Ready"})
        elif tool_s == "slack":
            params.update({"channel_id": "C_OPS", "message": "Notification"})
        elif tool_s == "google_drive":
            if act_s == "upload_file":
                params.update({"file_name": "report.json", "folder_id": "drv_reports"})
            elif act_s == "create_folder":
                params["folder_name"] = "Q4_Audit"
            else:
                params["folder_id"] = "drv_reports"

        tasks.append(
            DecomposedTask(
                step_id=f"step_{idx}",
                step_name=f"Step {idx}: {act_s}",
                description=f"Execute {tool_s}.{act_s}",
                tool=PlannedTool(tool_s),
                action=PlannedAction(act_s),
                parameters=params,
                explicit_depends_on=deps,
            )
        )
    return WorkflowPlanDraftInput(
        workflow_name=f"Eval {case.case_id}",
        workflow_description=case.instruction[:200],
        business_objective=case.instruction[:200],
        steps=tasks,
    )


class WorkflowEvaluator:
    """Evaluates schema validity, topological DAG correctness, approvals, and live/mock planning."""

    def __init__(self, *, planner: WorkflowPlanner | None = None) -> None:
        self._planner = planner or WorkflowPlanner(registry=get_tool_registry())

    async def evaluate(
        self,
        *,
        cases: list[EvaluationCase] | None = None,
        live_mode: bool = False,
    ) -> dict[str, Any]:
        target_cases = cases or [
            c
            for c in EVALUATION_DATASET
            if c.category in {"complex_multi_step_workflow", "approval_required"} and c.expected_actions
        ]

        valid_schema_count = 0
        dag_valid_count = 0
        approval_correct_count = 0
        latencies: list[float] = []
        records: list[dict[str, Any]] = []
        tokens_in, tokens_out = 0, 0

        for case in target_cases:
            t0 = time.perf_counter()
            if live_mode:
                try:
                    resp = await self._planner.plan_from_instruction(
                        instruction=case.instruction,
                        include_visualization=False,
                    )
                    wf = resp.workflow
                    if resp.usage:
                        tokens_in += resp.usage.input_tokens or 0
                        tokens_out += resp.usage.output_tokens or 0
                except Exception as exc:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    records.append(
                        {
                            "case_id": case.case_id,
                            "split": case.split,
                            "category": case.category,
                            "passed": False,
                            "latency_ms": ms,
                            "error": str(exc),
                        }
                    )
                    continue
            else:
                draft = _build_draft_from_case(case)
                val_resp = self._planner.validate_draft(draft)
                wf = val_resp.workflow

            schema_ok = wf.validation_results.is_valid_draft
            dag_ok = _are_dependencies_respected(wf.execution_order, wf.dependencies) and len(wf.steps) > 0
            app_ok = wf.approval_requirements.required == case.expected_approval_required

            if schema_ok:
                valid_schema_count += 1
            if dag_ok:
                dag_valid_count += 1
            if app_ok:
                approval_correct_count += 1

            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            latencies.append(ms)
            passed = schema_ok and dag_ok and app_ok
            records.append(
                {
                    "case_id": case.case_id,
                    "split": case.split,
                    "category": case.category,
                    "passed": passed,
                    "expected": {"approval_required": case.expected_approval_required},
                    "actual": {
                        "schema_valid": schema_ok,
                        "dag_valid": dag_ok,
                        "step_count": len(wf.steps),
                        "approval_required": wf.approval_requirements.required,
                    },
                    "latency_ms": ms,
                }
            )

        total = max(1, len(target_cases))
        return {
            "module": "workflow",
            "mode": "live" if live_mode else "mocked",
            "total": len(target_cases),
            "schema_validity_rate": round(valid_schema_count / total, 4),
            "dag_validity_rate": round(dag_valid_count / total, 4),
            "approval_correctness_rate": round(approval_correct_count / total, 4),
            "avg_latency_ms": round(sum(latencies) / max(1, len(latencies)), 2),
            "tokens": {"input_tokens": tokens_in, "output_tokens": tokens_out},
            "records": records,
        }
