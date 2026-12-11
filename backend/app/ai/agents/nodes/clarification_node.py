import time
from typing import Any

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.state import AgentState
from app.schemas.agent import AgentProcessingStage, AgentStatus


def build_clarification_node():
    async def clarification_node(state: AgentState) -> dict[str, Any]:
        """Generate concise clarification questions without inventing missing details."""
        t0 = time.perf_counter()
        questions = list(state.get("clarification_questions", []))
        missing = list(state.get("missing_information", []))

        if not questions and missing:
            questions = [f"Please specify '{field}'." for field in missing]
        if not questions:
            questions = ["Please provide the specific data source, identifiers, or target details needed."]

        bullet_lines = "\n".join(f"- {q}" for q in questions)
        msg = (
            "Clarification is required before running the simulated workflow:\n"
            f"{bullet_lines}"
        )

        return {
            "clarification_questions": questions,
            "requires_clarification": True,
            "agent_status": AgentStatus.CLARIFICATION_REQUIRED.value,
            "current_stage": AgentProcessingStage.CLARIFICATION.value,
            "final_response": msg,
            **make_trace(
                node="clarification",
                started_at=t0,
                stage=AgentProcessingStage.CLARIFICATION.value,
                status=AgentStatus.CLARIFICATION_REQUIRED.value,
                transition="clarification->response",
            ),
        }

    return clarification_node
