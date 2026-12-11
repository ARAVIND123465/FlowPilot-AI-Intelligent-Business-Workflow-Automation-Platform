import time
from typing import Any

from langchain_core.messages import HumanMessage

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.state import AgentState
from app.ai.prompts import PromptBuilder
from app.schemas.agent import MAX_AGENT_INSTRUCTION_LENGTH, AgentProcessingStage, AgentStatus


def build_input_node(prompt_builder: PromptBuilder | None = None):
    builder = prompt_builder or PromptBuilder()

    async def input_node(state: AgentState) -> dict[str, Any]:
        """Validate user instruction bounds without calling any LLM."""
        t0 = time.perf_counter()
        raw_instruction = state.get("instruction", "")
        cleaned = raw_instruction.strip() if isinstance(raw_instruction, str) else ""

        if not cleaned:
            return {
                "current_stage": AgentProcessingStage.ERROR_HANDLING.value,
                "agent_status": AgentStatus.FAILED.value,
                "error_info": "User instruction must not be empty or whitespace only.",
                "error_category": "INVALID_AGENT_INPUT",
                **make_trace(
                    node="input_validation",
                    started_at=t0,
                    stage=AgentProcessingStage.INPUT_VALIDATION.value,
                    status=AgentStatus.FAILED.value,
                    transition="START->input_validation->error_handling",
                ),
            }

        if len(cleaned) > MAX_AGENT_INSTRUCTION_LENGTH:
            return {
                "current_stage": AgentProcessingStage.ERROR_HANDLING.value,
                "agent_status": AgentStatus.FAILED.value,
                "error_info": (
                    f"User instruction exceeds the maximum length of {MAX_AGENT_INSTRUCTION_LENGTH} characters."
                ),
                "error_category": "INVALID_AGENT_INPUT",
                **make_trace(
                    node="input_validation",
                    started_at=t0,
                    stage=AgentProcessingStage.INPUT_VALIDATION.value,
                    status=AgentStatus.FAILED.value,
                    transition="START->input_validation->error_handling",
                ),
            }

        safe_instruction = builder._sanitize_user_instruction(cleaned)
        return {
            "instruction": cleaned,
            "messages": [HumanMessage(content=f"<untrusted_user_instruction>\n{safe_instruction}\n</untrusted_user_instruction>")],
            "current_stage": AgentProcessingStage.INTENT_CLASSIFICATION.value,
            "agent_status": AgentStatus.CLASSIFYING.value,
            **make_trace(
                node="input_validation",
                started_at=t0,
                stage=AgentProcessingStage.INPUT_VALIDATION.value,
                status=AgentStatus.CLASSIFYING.value,
                transition="START->input_validation->intent_classification",
            ),
        }

    return input_node
