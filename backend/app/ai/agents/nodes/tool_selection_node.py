import time
import uuid
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.policies import AgentPolicyGuard
from app.ai.agents.state import AgentState
from app.ai.langchain_engine.model_factory import LangChainModelFactory, map_langchain_exception
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.langchain_engine.tool_adapter import ToolAdapter
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.schemas.agent import AgentProcessingStage, AgentStatus


def build_tool_selection_node(
    model_factory: LangChainModelFactory,
    tool_adapter: ToolAdapter | None = None,
    declaration_builder: FunctionDeclarationBuilder | None = None,
    prompt_adapter: PromptAdapter | None = None,
    output_adapter: OutputAdapter | None = None,
):
    builder = declaration_builder or FunctionDeclarationBuilder()
    t_adapter = tool_adapter or ToolAdapter(declaration_builder=builder)
    prompts = prompt_adapter or PromptAdapter()
    outputs = output_adapter or OutputAdapter()

    async def tool_selection_node(state: AgentState) -> dict[str, Any]:
        """Bind candidate LangChain tools and extract model-proposed tool calls."""
        t0 = time.perf_counter()

        if AgentPolicyGuard.is_llm_limit_reached(state):
            return {
                "proposed_tool_calls": [],
                "agent_status": AgentStatus.LIMIT_REACHED.value,
                "current_stage": AgentProcessingStage.FINAL_RESPONSE.value,
                **make_trace(
                    node="tool_selection",
                    started_at=t0,
                    stage=AgentProcessingStage.TOOL_SELECTION.value,
                    status=AgentStatus.LIMIT_REACHED.value,
                    transition="tool_selection->response(limit_reached)",
                ),
            }

        pairs: list[tuple[str, str]] = []
        for fn_name in state.get("candidate_function_names", []):
            resolved = builder.resolve(fn_name)
            if resolved is not None:
                pairs.append(resolved)

        lc_tools = t_adapter.build_tools_for_pairs(pairs)
        prompt_pkg = prompts.build_tool_calling_prompt(user_instruction=state["instruction"])

        seen_note = ""
        if state.get("seen_tool_signatures"):
            seen_note = (
                "\nAlready simulated tool calls in this run (do NOT repeat identical calls): "
                + ", ".join(state["seen_tool_signatures"])
            )

        convo: list[Any] = [
            SystemMessage(content=prompt_pkg.variables["system_content"] + seen_note),
            *list(state.get("messages", [])),
        ]
        if not any(isinstance(m, HumanMessage) for m in convo):
            convo.append(HumanMessage(content=prompt_pkg.variables["human_content"]))

        try:
            chat_model = model_factory.get_chat_model()
            bound_model = chat_model.bind_tools(lc_tools) if lc_tools else chat_model
            ai_msg: AIMessage = await bound_model.ainvoke(convo)
        except Exception as exc:
            mapped = map_langchain_exception(exc)
            return {
                "model_invocation_count": state["model_invocation_count"] + 1,
                "current_stage": AgentProcessingStage.ERROR_HANDLING.value,
                "agent_status": AgentStatus.FAILED.value,
                "error_info": mapped.message,
                "error_category": mapped.code,
                **make_trace(
                    node="tool_selection",
                    started_at=t0,
                    stage=AgentProcessingStage.TOOL_SELECTION.value,
                    status=AgentStatus.FAILED.value,
                    transition="tool_selection->error_handling",
                ),
            }

        usage = outputs.extract_usage(ai_msg)
        in_tok = state["input_tokens"] + ((usage.input_tokens or 0) if usage else 0)
        out_tok = state["output_tokens"] + ((usage.output_tokens or 0) if usage else 0)

        raw_calls = getattr(ai_msg, "tool_calls", None) or []
        proposed: list[dict[str, Any]] = []
        for tc in raw_calls:
            tc_name = str(tc.get("name", "")).strip()
            tc_id = tc.get("id") or f"ag_{uuid.uuid4().hex[:8]}"
            tc_args = tc.get("args")
            proposed.append(
                {
                    "call_id": tc_id,
                    "function_name": tc_name,
                    "arguments": tc_args,
                }
            )

        text_out = outputs.extract_text(ai_msg)
        if not proposed:
            # Model asked a clarification question or answered directly without proposing tools
            questions = list(state.get("clarification_questions", []))
            needs_clarif = any(
                kw in text_out.lower() for kw in ("please provide", "missing", "which spreadsheet", "which file")
            )
            if needs_clarif and text_out:
                questions.append(text_out)
            return {
                "messages": [ai_msg],
                "proposed_tool_calls": [],
                "requires_clarification": needs_clarif,
                "clarification_questions": list(dict.fromkeys(questions)),
                "final_response": text_out,
                "model_invocation_count": state["model_invocation_count"] + 1,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                **make_trace(
                    node="tool_selection",
                    started_at=t0,
                    stage=AgentProcessingStage.TOOL_SELECTION.value,
                    status="no_tool_proposed",
                    transition="tool_selection->clarification_or_response",
                ),
            }

        return {
            "messages": [ai_msg],
            "proposed_tool_calls": proposed,
            "model_invocation_count": state["model_invocation_count"] + 1,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "current_stage": AgentProcessingStage.TOOL_VALIDATION.value,
            "agent_status": AgentStatus.VALIDATING.value,
            **make_trace(
                node="tool_selection",
                started_at=t0,
                stage=AgentProcessingStage.TOOL_SELECTION.value,
                status=AgentStatus.VALIDATING.value,
                transition=f"tool_selection->tool_validation(count={len(proposed)})",
            ),
        }

    return tool_selection_node
