import json
from typing import Any

from app.execution.handlers.base import ExecutionHandler, HandlerExecutionResult
from app.execution.policies import resolve_sandbox_path


class LocalReportGeneratorHandler(ExecutionHandler):
    """Generates structured local workflow summary, validation, and duplicate reports."""

    _ACTIONS = frozenset({"generate_summary", "generate_validation_report", "generate_duplicate_report"})

    def supports(self, tool: str, action: str) -> bool:
        return tool == "report_generator" and action in self._ACTIONS

    def execute(self, tool: str, action: str, arguments: dict[str, Any]) -> HandlerExecutionResult:
        title = str(
            arguments.get("report_name")
            or arguments.get("report_title")
            or f"FlowPilot {action.replace('_', ' ').title()}"
        )
        rows = arguments.get("_runtime_rows") or arguments.get("rows") or []
        dup_count = arguments.get("_runtime_duplicate_count") if "_runtime_duplicate_count" in arguments else arguments.get("duplicate_count")
        invalid_count = arguments.get("_runtime_invalid_count") if "_runtime_invalid_count" in arguments else arguments.get("invalid_count")

        summary = {
            "report_title": title,
            "action": action,
            "dataset_reference": arguments.get("dataset_reference"),
            "row_count": len(rows) if isinstance(rows, list) else 0,
            "duplicate_count": dup_count,
            "invalid_count": invalid_count,
        }

        report_rel = f"reports/{action}_latest.json"
        out_path = resolve_sandbox_path(report_rel, must_exist=False)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

        return HandlerExecutionResult(
            output={
                "report_reference": f"local_rep_{action}",
                "report_name": title,
                "report_format": str(arguments.get("report_format") or "json"),
                "report_path": f"reports/{out_path.name}",
                "record_count": summary["row_count"],
                "summary": summary,
            },
            is_simulated=False,
            external_execution=False,
            is_idempotent=True,
        )
