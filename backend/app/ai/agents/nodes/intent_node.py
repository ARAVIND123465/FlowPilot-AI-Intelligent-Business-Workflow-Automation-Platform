import time
from typing import Any

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.policies import AgentPolicyGuard
from app.ai.agents.state import AgentState
from app.ai.base import LLMError
from app.ai.langchain_engine.chains.intent_chain import IntentClassificationChain
from app.ai.structured_output.exceptions import StructuredOutputError
from app.schemas.agent import AgentProcessingStage, AgentStatus


def build_intent_node(intent_chain: IntentClassificationChain):
    async def intent_node(state: AgentState) -> dict[str, Any]:
        """Classify business intent, entities, missing info, and safety support."""
        t0 = time.perf_counter()

        if AgentPolicyGuard.is_llm_limit_reached(state):
            return {
                "agent_status": AgentStatus.LIMIT_REACHED.value,
                "error_info": "Model invocation limit reached before intent classification.",
                "error_category": "AGENT_LIMIT_EXCEEDED",
                **make_trace(
                    node="intent_classification",
                    started_at=t0,
                    stage=AgentProcessingStage.INTENT_CLASSIFICATION.value,
                    status=AgentStatus.LIMIT_REACHED.value,
                    transition="intent_classification->error_handling",
                ),
            }

        try:
            lc_resp = await intent_chain.ainvoke(instruction=state["instruction"])
        except (LLMError, StructuredOutputError) as exc:
            return {
                "model_invocation_count": state["model_invocation_count"] + 1,
                "current_stage": AgentProcessingStage.ERROR_HANDLING.value,
                "agent_status": AgentStatus.FAILED.value,
                "error_info": exc.message,
                "error_category": exc.code,
                **make_trace(
                    node="intent_classification",
                    started_at=t0,
                    stage=AgentProcessingStage.INTENT_CLASSIFICATION.value,
                    status=AgentStatus.FAILED.value,
                    transition="intent_classification->error_handling",
                ),
            }

        res = lc_resp.result
        in_tok = state["input_tokens"] + ((res.usage.input_tokens or 0) if res.usage else 0)
        out_tok = state["output_tokens"] + ((res.usage.output_tokens or 0) if res.usage else 0)
        invocations = state["model_invocation_count"] + max(1, lc_resp.metadata.model_invocation_count)

        missing_fields = [m.field_name for m in res.missing_information]
        questions = list(res.clarification_questions) or [m.question for m in res.missing_information]

        next_status = AgentStatus.SELECTING_TOOLS.value
        if not res.is_supported or res.primary_intent.value == "unsupported":
            next_status = AgentStatus.UNSUPPORTED.value
        elif res.requires_clarification:
            next_status = AgentStatus.CLARIFICATION_REQUIRED.value

        return {
            "primary_intent": res.primary_intent.value,
            "secondary_intents": [s.value for s in res.secondary_intents],
            "business_objective": res.business_objective,
            "extracted_entities": [e.model_dump() for e in res.entities],
            "requested_actions": [a.action for a in res.requested_actions],
            "required_integrations": [i.value for i in res.required_integrations],
            "is_supported": res.is_supported,
            "unsupported_reason": res.unsupported_reason,
            "missing_information": missing_fields,
            "clarification_questions": list(dict.fromkeys(questions)),
            "requires_clarification": res.requires_clarification,
            "approval_required": res.requires_approval,
            "model_invocation_count": invocations,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "current_stage": AgentProcessingStage.TOOL_DISCOVERY.value,
            "agent_status": next_status,
            **make_trace(
                node="intent_classification",
                started_at=t0,
                stage=AgentProcessingStage.INTENT_CLASSIFICATION.value,
                status=next_status,
                transition=f"intent_classification->{res.next_stage.value}",
            ),
        }

    return intent_node
