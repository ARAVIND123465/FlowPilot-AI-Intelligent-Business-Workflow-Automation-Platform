import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from app.schemas.agent import AgentProcessingStage, AgentStatus
from app.schemas.intent import BusinessIntent


class AgentState(TypedDict):
    """Strongly typed LangGraph agent state with safe reducers and request isolation."""

    request_id: str
    instruction: str
    messages: Annotated[list[AnyMessage], add_messages]

    # Intent & discovery state
    primary_intent: str
    secondary_intents: list[str]
    business_objective: str
    extracted_entities: list[dict[str, Any]]
    requested_actions: list[str]
    required_integrations: list[str]
    is_supported: bool
    unsupported_reason: str | None
    candidate_tools: list[dict[str, Any]]
    candidate_function_names: list[str]

    # Reasoning, validation, and simulation state
    reasoning_decision: str | None
    reasoning_summary: str | None
    proposed_tool_calls: list[dict[str, Any]]
    validated_tool_calls: list[dict[str, Any]]
    simulated_tool_results: Annotated[list[dict[str, Any]], operator.add]
    seen_tool_signatures: list[str]

    # RAG knowledge retrieval state (Task 11)
    rag_needed: bool
    rag_knowledge_base_id: str | None
    rag_context_text: str
    rag_citations: list[dict[str, Any]]
    rag_missing_evidence: bool

    # Clarification & approval state
    missing_information: list[str]
    clarification_questions: list[str]
    requires_clarification: bool
    approval_required: bool
    approval_summary: dict[str, Any]

    # Lifecycle, counters & observability
    current_stage: str
    agent_status: str
    error_info: str | None
    error_category: str | None
    iteration_count: int
    model_invocation_count: int
    tool_call_count: int
    input_tokens: int
    output_tokens: int
    max_iterations: int
    max_tool_calls: int
    max_llm_calls: int
    node_traces: Annotated[list[dict[str, Any]], operator.add]
    state_transitions: Annotated[list[str], operator.add]
    final_response: str


def create_initial_state(
    *,
    request_id: str,
    instruction: str,
    max_iterations: int = 5,
    max_tool_calls: int = 5,
    max_llm_calls: int = 8,
) -> AgentState:
    """Create a fresh, isolated AgentState dictionary for a single request."""
    return AgentState(
        request_id=request_id,
        instruction=instruction,
        messages=[],
        primary_intent=BusinessIntent.CLARIFICATION_REQUIRED.value,
        secondary_intents=[],
        business_objective="",
        extracted_entities=[],
        requested_actions=[],
        required_integrations=[],
        is_supported=True,
        unsupported_reason=None,
        candidate_tools=[],
        candidate_function_names=[],
        reasoning_decision=None,
        reasoning_summary=None,
        proposed_tool_calls=[],
        validated_tool_calls=[],
        simulated_tool_results=[],
        seen_tool_signatures=[],
        missing_information=[],
        rag_needed=False,
        rag_knowledge_base_id=None,
        rag_context_text="",
        rag_citations=[],
        rag_missing_evidence=False,
        clarification_questions=[],
        requires_clarification=False,
        approval_required=False,
        approval_summary={},
        current_stage=AgentProcessingStage.INPUT_VALIDATION.value,
        agent_status=AgentStatus.RECEIVED.value,
        error_info=None,
        error_category=None,
        iteration_count=0,
        model_invocation_count=0,
        tool_call_count=0,
        input_tokens=0,
        output_tokens=0,
        max_iterations=max_iterations,
        max_tool_calls=max_tool_calls,
        max_llm_calls=max_llm_calls,
        node_traces=[],
        state_transitions=[],
        final_response="",
    )
