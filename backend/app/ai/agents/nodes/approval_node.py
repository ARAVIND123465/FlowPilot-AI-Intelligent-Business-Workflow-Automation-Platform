import time
from typing import Any

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.policies import redact_arguments_for_summary
from app.ai.agents.state import AgentState
from app.schemas.agent import AgentProcessingStage, AgentStatus
from app.schemas.tool_calling import ToolCallStatus


def build_approval_node():
    async def approval_node(state: AgentState) -> dict[str, Any]:
        """Human approval boundary: halt sensitive mutations and summarize safely."""
        t0 = time.perf_counter()
        validated = state.get("validated_tool_calls", [])
        gated = next(
            (v for v in validated if v.get("status") == ToolCallStatus.APPROVAL_REQUIRED.value),
            validated[-1] if validated else {},
        )

        fn_name = gated.get("function_name", "sensitive_action")
        redacted_args = redact_arguments_for_summary(gated.get("arguments", {}))
        issues = gated.get("issues", [])
        reason = (
            issues[0]
            if issues
            else f"Action '{fn_name}' modifies external data or sends external communications and requires explicit human approval."
        )

        approval_entry = {
            "function_name": fn_name,
            "tool": gated.get("tool_id"),
            "action": gated.get("action_id"),
            "arguments": redacted_args,
            "status": ToolCallStatus.APPROVAL_REQUIRED.value,
            "risk_level": gated.get("risk_level"),
            "requires_approval": True,
            "simulated_output": {
                "status": "approval_required",
                "external_execution": False,
                "reason": reason,
            },
            "error": None,
            "external_execution": False,
        }

        return {
            "agent_status": AgentStatus.APPROVAL_REQUIRED.value,
            "current_stage": AgentProcessingStage.APPROVAL_GATE.value,
            "approval_required": True,
            "approval_summary": {
                "required": True,
                "proposed_action": fn_name,
                "argument_summary": redacted_args,
                "reason": reason,
            },
            "simulated_tool_results": [approval_entry],
            "final_response": (
                f"Execution paused at human approval gate for '{fn_name}': {reason} "
                "No external operation was executed."
            ),
            **make_trace(
                node="approval",
                started_at=t0,
                stage=AgentProcessingStage.APPROVAL_GATE.value,
                status=AgentStatus.APPROVAL_REQUIRED.value,
                transition=f"approval->response({fn_name})",
            ),
        }

    return approval_node
