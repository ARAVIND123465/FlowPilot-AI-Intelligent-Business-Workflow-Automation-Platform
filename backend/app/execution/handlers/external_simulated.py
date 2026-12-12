from typing import Any

from app.ai.tool_calling.simulator import SIMULATION_HANDLERS
from app.execution.handlers.base import ExecutionHandler, HandlerExecutionResult
from app.execution.policies import EXTERNAL_PLANNED_TOOLS


class SimulatedExternalHandler(ExecutionHandler):
    """Safe boundary handler keeping external Google/Slack actions simulated until OAuth & auth exist."""

    def supports(self, tool: str, action: str) -> bool:
        return tool in EXTERNAL_PLANNED_TOOLS

    def execute(self, tool: str, action: str, arguments: dict[str, Any]) -> HandlerExecutionResult:
        fn = SIMULATION_HANDLERS.get(f"{tool}_{action}")
        if fn is not None:
            sim_out = fn(arguments)
        else:
            sim_out = {
                "status": "simulated",
                "tool": tool,
                "action": action,
                "external_execution": False,
                "notice": f"Simulated {tool}.{action} response. Live external integrations are disabled.",
            }
        # Guarantee external_execution always False in simulation payload
        if isinstance(sim_out, dict):
            sim_out["external_execution"] = False
        return HandlerExecutionResult(
            output=sim_out,
            is_simulated=True,
            external_execution=False,
            is_idempotent=action in {"read_rows", "get_columns", "list_files", "read_file", "draft_email"},
        )
