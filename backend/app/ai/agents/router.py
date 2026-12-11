from app.ai.agents.policies import AgentPolicyGuard
from app.ai.agents.state import AgentState
from app.ai.rag import should_retrieve_knowledge
from app.schemas.agent import AgentStatus, ReasoningAction
from app.schemas.intent import BusinessIntent
from app.schemas.tool_calling import ToolCallStatus


def route_after_input(state: AgentState) -> str:
    """Route valid instructions to intent_classification and invalid input to error_handling."""
    if state.get("error_info") or state.get("agent_status") == AgentStatus.FAILED.value:
        return "error_handling"
    return "intent_classification"


def route_after_intent(state: AgentState) -> str:
    """Deterministic conditional routing from classified intent (LLM never selects nodes)."""
    if state.get("error_info") or state.get("agent_status") == AgentStatus.FAILED.value:
        return "error_handling"

    if not state.get("is_supported", True) or state.get("primary_intent") == BusinessIntent.UNSUPPORTED.value:
        return "unsupported_request"

    if state.get("requires_clarification") or state.get("primary_intent") == BusinessIntent.CLARIFICATION_REQUIRED.value:
        return "clarification"

    primary_intent = state.get("primary_intent", "")
    if state.get("rag_knowledge_base_id") or should_retrieve_knowledge(state.get("instruction", ""), primary_intent):
        return "knowledge_retrieval"

    if primary_intent == BusinessIntent.GENERAL_BUSINESS_QUESTION.value:
        return "business_assistance"

    return "tool_discovery"


def route_after_retrieval(state: AgentState) -> str:
    """Route deterministically from knowledge retrieval to assistance or workflow tool discovery."""
    if state.get("error_info"):
        return "error_handling"
    if state.get("primary_intent") == BusinessIntent.GENERAL_BUSINESS_QUESTION.value:
        return "business_assistance"
    return "tool_discovery"


def route_after_discovery(state: AgentState) -> str:
    """Route from tool_discovery to reasoning (or clarification/error if no tools available)."""
    if state.get("error_info"):
        return "error_handling"
    if not state.get("candidate_function_names"):
        return "clarification"
    return "reasoning"


def route_after_reasoning(state: AgentState) -> str:
    """Route from reasoning decision to tool_selection, clarification, response, or error."""
    if state.get("error_info"):
        return "error_handling"

    if state.get("agent_status") == AgentStatus.LIMIT_REACHED.value:
        return "response"

    decision = state.get("reasoning_decision")
    if decision == ReasoningAction.SELECT_TOOL.value:
        return "tool_selection"
    if decision == ReasoningAction.REQUEST_CLARIFICATION.value:
        return "clarification"
    return "response"


def route_after_tool_selection(state: AgentState) -> str:
    """Route from tool_selection to validation, clarification, response, or error."""
    if state.get("error_info"):
        return "error_handling"
    if state.get("proposed_tool_calls"):
        return "tool_validation"
    if state.get("requires_clarification"):
        return "clarification"
    return "response"


def route_after_validation(state: AgentState) -> str:
    """Route from tool_validation deterministically based on validated call statuses."""
    if state.get("error_info"):
        return "error_handling"
    if state.get("agent_status") == AgentStatus.LIMIT_REACHED.value:
        return "response"

    validated = state.get("validated_tool_calls", [])
    if not validated:
        return "response"

    statuses = [v.get("status") for v in validated]
    if ToolCallStatus.UNSUPPORTED.value in statuses:
        return "error_handling"
    if ToolCallStatus.FAILED.value in statuses:
        return "error_handling"
    if ToolCallStatus.CLARIFICATION_REQUIRED.value in statuses:
        return "clarification"
    if ToolCallStatus.APPROVAL_REQUIRED.value in statuses or state.get("approval_required"):
        return "approval"
    return "execution"


def route_after_execution(state: AgentState) -> str:
    """After simulated execution, loop back to reasoning unless limits or errors hit."""
    if state.get("error_info"):
        return "error_handling"
    if (
        AgentPolicyGuard.is_iteration_limit_reached(state)
        or AgentPolicyGuard.is_tool_call_limit_reached(state)
        or AgentPolicyGuard.is_llm_limit_reached(state)
        or state.get("agent_status") == AgentStatus.LIMIT_REACHED.value
    ):
        return "response"
    return "reasoning"
