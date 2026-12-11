import json
import time
from typing import Any

from langchain_core.messages import ToolMessage

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.state import AgentState
from app.ai.tool_calling.dispatcher import ToolDispatcher
from app.schemas.agent import AgentProcessingStage, AgentStatus
from app.schemas.tool_calling import ProposedFunctionCall, ToolCallStatus


def build_execution_node(dispatcher: ToolDispatcher | None = None):
    disp = dispatcher or ToolDispatcher()

    async def execution_node(state: AgentState) -> dict[str, Any]:
        """Run validated non-approval tool calls strictly through allowlisted simulation handlers."""
        t0 = time.perf_counter()
        validated = state.get("validated_tool_calls", [])
        tool_messages: list[ToolMessage] = []
        sim_results: list[dict[str, Any]] = []
        seen_sigs = list(state.get("seen_tool_signatures", []))
        call_count = state["tool_call_count"]

        for entry in validated:
            if entry.get("status") != ToolCallStatus.VALIDATED.value:
                continue

            fn_name = entry["function_name"]
            call_id = entry.get("call_id") or fn_name
            args = dict(entry.get("arguments", {}))
            p_call = ProposedFunctionCall(
                call_id=call_id,
                function_name=fn_name,
                arguments=args,
                tool_id=entry.get("tool_id"),
                action_id=entry.get("action_id"),
            )

            exec_res = disp.dispatch(p_call)
            call_count += 1
            if entry.get("signature") and entry["signature"] not in seen_sigs:
                seen_sigs.append(entry["signature"])

            result_record = {
                "function_name": exec_res.function_name,
                "tool": exec_res.tool_id,
                "action": exec_res.action_id,
                "arguments": args,
                "status": exec_res.status.value,
                "risk_level": exec_res.validation.risk_level,
                "requires_approval": exec_res.validation.requires_approval,
                "simulated_output": exec_res.simulated_output,
                "error": exec_res.error,
                "external_execution": False,
            }
            sim_results.append(result_record)

            payload_text = json.dumps(
                exec_res.simulated_output or {"status": exec_res.status.value, "external_execution": False}
            )
            tool_messages.append(ToolMessage(tool_call_id=call_id, content=payload_text))

        limit_hit = (
            state["iteration_count"] >= state["max_iterations"]
            or call_count >= state["max_tool_calls"]
            or state["model_invocation_count"] >= state["max_llm_calls"]
        )
        next_status = AgentStatus.LIMIT_REACHED.value if limit_hit else AgentStatus.SIMULATING.value

        return {
            "messages": tool_messages,
            "simulated_tool_results": sim_results,
            "seen_tool_signatures": seen_sigs,
            "tool_call_count": call_count,
            "proposed_tool_calls": [],
            "validated_tool_calls": [],
            "agent_status": next_status,
            "current_stage": AgentProcessingStage.SIMULATED_EXECUTION.value,
            **make_trace(
                node="execution",
                started_at=t0,
                stage=AgentProcessingStage.SIMULATED_EXECUTION.value,
                status=next_status,
                transition=f"execution->next(simulated={len(sim_results)})",
            ),
        }

    return execution_node
