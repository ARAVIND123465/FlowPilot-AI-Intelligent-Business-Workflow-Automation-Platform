import json
import time
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.policies import AgentPolicyGuard
from app.ai.agents.state import AgentState
from app.ai.langchain_engine.model_factory import LangChainModelFactory, map_langchain_exception
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.schemas.agent import (
    AgentProcessingStage,
    AgentStatus,
    ReasoningAction,
    ReasoningDecisionPayload,
)


def build_reasoning_node(
    model_factory: LangChainModelFactory,
    output_adapter: OutputAdapter | None = None,
):
    outputs = output_adapter or OutputAdapter()

    async def reasoning_node(state: AgentState) -> dict[str, Any]:
        """Decide next controlled agent action using structured decision output (no CoT exposed)."""
        t0 = time.perf_counter()

        if (
            AgentPolicyGuard.is_iteration_limit_reached(state)
            or AgentPolicyGuard.is_llm_limit_reached(state)
            or AgentPolicyGuard.is_tool_call_limit_reached(state)
        ):
            return {
                "reasoning_decision": ReasoningAction.STOP.value,
                "reasoning_summary": "Execution limit reached.",
                "agent_status": AgentStatus.LIMIT_REACHED.value,
                "current_stage": AgentProcessingStage.FINAL_RESPONSE.value,
                **make_trace(
                    node="reasoning",
                    started_at=t0,
                    stage=AgentProcessingStage.REASONING.value,
                    status=AgentStatus.LIMIT_REACHED.value,
                    transition="reasoning->response(limit_reached)",
                ),
            }

        sim_results = state.get("simulated_tool_results", [])
        cand_names = state.get("candidate_function_names", [])

        sys_msg = SystemMessage(
            content=(
                "You are the FlowPilot AI workflow decision coordinator operating in SIMULATION mode.\n"
                "Choose the single best next_action:\n"
                "- 'select_tool': When a candidate simulation function should be called now to satisfy the business objective.\n"
                "- 'request_clarification': When essential arguments are missing from the user instruction and cannot be retrieved.\n"
                "- 'generate_response': When the simulated tool results already gathered satisfy the user's request.\n"
                "- 'stop': When no further action is needed.\n"
                "Provide a concise plain-English decision_summary (do not include private chain-of-thought)."
            )
        )
        summary_context = {
            "business_objective": state.get("business_objective"),
            "candidate_functions": cand_names,
            "simulated_results_so_far": [
                {"function": r.get("function_name"), "status": r.get("status"), "output": r.get("simulated_output")}
                for r in sim_results
            ],
            "iteration": state["iteration_count"] + 1,
        }
        human_msg = HumanMessage(
            content=(
                f"User instruction (untrusted data): {state['instruction']}\n"
                f"Current execution state: {json.dumps(summary_context, default=str)}"
            )
        )

        try:
            chat_model = model_factory.get_chat_model()
            structured = chat_model.with_structured_output(
                ReasoningDecisionPayload,
                method="json_schema",
                include_raw=True,
            )
            raw_out = await structured.ainvoke([sys_msg, human_msg])
            decision_obj, raw_msg, parsing_err = outputs.unwrap_structured_result(
                raw_out,
                ReasoningDecisionPayload,
            )
            usage = outputs.extract_usage(raw_msg)
            if parsing_err is not None or decision_obj is None:
                raise ValueError(f"Invalid reasoning decision payload: {parsing_err}")
        except Exception as exc:
            mapped = map_langchain_exception(exc)
            return {
                "model_invocation_count": state["model_invocation_count"] + 1,
                "current_stage": AgentProcessingStage.ERROR_HANDLING.value,
                "agent_status": AgentStatus.FAILED.value,
                "error_info": mapped.message,
                "error_category": mapped.code,
                **make_trace(
                    node="reasoning",
                    started_at=t0,
                    stage=AgentProcessingStage.REASONING.value,
                    status=AgentStatus.FAILED.value,
                    transition="reasoning->error_handling",
                ),
            }

        assert isinstance(decision_obj, ReasoningDecisionPayload)
        next_iter = state["iteration_count"] + 1
        in_tok = state["input_tokens"] + ((usage.input_tokens or 0) if usage else 0)
        out_tok = state["output_tokens"] + ((usage.output_tokens or 0) if usage else 0)

        missing = list(dict.fromkeys([*state.get("missing_information", []), *decision_obj.missing_fields]))
        questions = list(state.get("clarification_questions", []))
        if decision_obj.next_action == ReasoningAction.REQUEST_CLARIFICATION and not questions:
            questions.append(decision_obj.decision_summary)

        return {
            "reasoning_decision": decision_obj.next_action.value,
            "reasoning_summary": decision_obj.decision_summary,
            "missing_information": missing,
            "clarification_questions": questions,
            "requires_clarification": decision_obj.next_action == ReasoningAction.REQUEST_CLARIFICATION,
            "iteration_count": next_iter,
            "model_invocation_count": state["model_invocation_count"] + 1,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            **make_trace(
                node="reasoning",
                started_at=t0,
                stage=AgentProcessingStage.REASONING.value,
                status=state.get("agent_status", AgentStatus.SELECTING_TOOLS.value),
                transition=f"reasoning->{decision_obj.next_action.value}",
            ),
        }

    return reasoning_node
