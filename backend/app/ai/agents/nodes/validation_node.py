import time
from typing import Any

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.policies import AgentPolicyGuard, canonical_tool_signature
from app.ai.agents.state import AgentState
from app.ai.tool_calling.call_validator import ToolCallValidator
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.schemas.agent import AgentProcessingStage, AgentStatus
from app.schemas.tool_calling import ProposedFunctionCall, ToolCallStatus


def build_validation_node(
    call_validator: ToolCallValidator | None = None,
    declaration_builder: FunctionDeclarationBuilder | None = None,
):
    builder = declaration_builder or FunctionDeclarationBuilder(include_aliases=True)
    validator = call_validator or ToolCallValidator(declaration_builder=builder)

    async def validation_node(state: AgentState) -> dict[str, Any]:
        """Validate proposed tool calls, detect repeated calls, and enforce approval boundaries."""
        t0 = time.perf_counter()
        proposed = state.get("proposed_tool_calls", [])
        validated_list: list[dict[str, Any]] = []
        clarification_qs = list(state.get("clarification_questions", []))
        missing_fields = list(state.get("missing_information", []))

        remaining_budget = state["max_tool_calls"] - state["tool_call_count"]
        if remaining_budget <= 0:
            return {
                "validated_tool_calls": [],
                "agent_status": AgentStatus.LIMIT_REACHED.value,
                "current_stage": AgentProcessingStage.FINAL_RESPONSE.value,
                **make_trace(
                    node="tool_validation",
                    started_at=t0,
                    stage=AgentProcessingStage.TOOL_VALIDATION.value,
                    status=AgentStatus.LIMIT_REACHED.value,
                    transition="tool_validation->response(limit_reached)",
                ),
            }

        approval_needed = False
        error_msg: str | None = None
        error_cat: str | None = None
        unsupported_hit = False

        for raw_call in proposed[:remaining_budget]:
            fn_name = str(raw_call.get("function_name", "")).strip()
            call_id = raw_call.get("call_id")
            raw_args = raw_call.get("arguments")

            if not isinstance(raw_args, dict):
                error_msg = f"Tool '{fn_name}' proposed malformed non-dictionary arguments."
                error_cat = "INVALID_TOOL_ARGUMENTS"
                validated_list.append(
                    {
                        "call_id": call_id,
                        "function_name": fn_name,
                        "tool_id": None,
                        "action_id": None,
                        "arguments": {},
                        "status": ToolCallStatus.FAILED.value,
                        "issues": [error_msg],
                        "requires_approval": False,
                        "risk_level": None,
                    }
                )
                break

            sig = canonical_tool_signature(fn_name, raw_args)
            if AgentPolicyGuard.is_repeated_tool_call(state, sig):
                return {
                    "validated_tool_calls": [],
                    "agent_status": AgentStatus.LIMIT_REACHED.value,
                    "reasoning_summary": f"Stopped repeated identical tool call '{fn_name}'.",
                    **make_trace(
                        node="tool_validation",
                        started_at=t0,
                        stage=AgentProcessingStage.TOOL_VALIDATION.value,
                        status=AgentStatus.LIMIT_REACHED.value,
                        transition="tool_validation->response(repeated_call_blocked)",
                    ),
                }

            resolved = builder.resolve(fn_name)
            p_call = ProposedFunctionCall(
                call_id=call_id,
                function_name=fn_name,
                arguments=dict(raw_args),
                tool_id=resolved[0] if resolved else None,
                action_id=resolved[1] if resolved else None,
            )
            val = validator.validate_call(p_call)

            entry = {
                "call_id": call_id,
                "function_name": fn_name,
                "tool_id": val.tool_id,
                "action_id": val.action_id,
                "arguments": dict(raw_args),
                "status": val.status.value,
                "issues": list(val.issues),
                "missing_arguments": list(val.missing_arguments),
                "requires_approval": val.requires_approval,
                "risk_level": val.risk_level,
                "signature": sig,
            }
            validated_list.append(entry)

            if val.status == ToolCallStatus.UNSUPPORTED:
                unsupported_hit = True
                error_msg = "; ".join(val.issues) or f"Unsupported function '{fn_name}'."
                error_cat = "UNSUPPORTED_TOOL"
                break
            if val.status == ToolCallStatus.FAILED:
                error_msg = "; ".join(val.issues) or f"Invalid arguments for '{fn_name}'."
                error_cat = "INVALID_TOOL_ARGUMENTS"
                break
            if val.status == ToolCallStatus.CLARIFICATION_REQUIRED:
                for m in val.missing_arguments:
                    if m not in missing_fields:
                        missing_fields.append(m)
                    clarification_qs.append(f"Please provide '{m}' for '{fn_name}'.")
                break
            if val.status == ToolCallStatus.APPROVAL_REQUIRED:
                approval_needed = True
                break

        next_status = AgentStatus.SIMULATING.value
        if unsupported_hit:
            next_status = AgentStatus.UNSUPPORTED.value
        elif error_msg:
            next_status = AgentStatus.FAILED.value
        elif approval_needed:
            next_status = AgentStatus.APPROVAL_REQUIRED.value
        elif any(v["status"] == ToolCallStatus.CLARIFICATION_REQUIRED.value for v in validated_list):
            next_status = AgentStatus.CLARIFICATION_REQUIRED.value

        return {
            "validated_tool_calls": validated_list,
            "missing_information": missing_fields,
            "clarification_questions": list(dict.fromkeys(clarification_qs)),
            "approval_required": approval_needed or state.get("approval_required", False),
            "error_info": error_msg,
            "error_category": error_cat,
            "agent_status": next_status,
            **make_trace(
                node="tool_validation",
                started_at=t0,
                stage=AgentProcessingStage.TOOL_VALIDATION.value,
                status=next_status,
                transition=f"tool_validation->{next_status}",
            ),
        }

    return validation_node
