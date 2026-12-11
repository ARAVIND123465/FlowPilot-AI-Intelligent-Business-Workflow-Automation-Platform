import time
from typing import Any

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.state import AgentState
from app.schemas.agent import AgentProcessingStage, AgentStatus


def build_error_node():
    async def error_node(state: AgentState) -> dict[str, Any]:
        """Safely handle validation, provider, and execution errors without leaking secrets."""
        t0 = time.perf_counter()
        err_msg = state.get("error_info") or "An error prevented the agent from completing this request."
        terminal = (
            AgentStatus.UNSUPPORTED.value
            if state.get("agent_status") == AgentStatus.UNSUPPORTED.value
            else AgentStatus.FAILED.value
        )

        return {
            "agent_status": terminal,
            "current_stage": AgentProcessingStage.ERROR_HANDLING.value,
            "final_response": err_msg,
            **make_trace(
                node="error_handling",
                started_at=t0,
                stage=AgentProcessingStage.ERROR_HANDLING.value,
                status=terminal,
                transition=f"error_handling->END({terminal})",
            ),
        }

    return error_node
