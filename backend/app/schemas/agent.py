from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.intent import BusinessIntent
from app.schemas.llm import LLMUsageSchema

MAX_AGENT_INSTRUCTION_LENGTH = 4000


class AgentStatus(str, Enum):
    """Lifecycle and terminal outcomes for the FlowPilot LangGraph business agent."""

    RECEIVED = "received"
    CLASSIFYING = "classifying"
    SELECTING_TOOLS = "selecting_tools"
    VALIDATING = "validating"
    SIMULATING = "simulating"
    CLARIFICATION_REQUIRED = "clarification_required"
    APPROVAL_REQUIRED = "approval_required"
    SIMULATION_COMPLETED = "simulation_completed"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"
    LIMIT_REACHED = "limit_reached"


class AgentProcessingStage(str, Enum):
    """Named stages inside the LangGraph StateGraph workflow."""

    INPUT_VALIDATION = "input_validation"
    INTENT_CLASSIFICATION = "intent_classification"
    KNOWLEDGE_RETRIEVAL = "knowledge_retrieval"
    TOOL_DISCOVERY = "tool_discovery"
    REASONING = "reasoning"
    TOOL_SELECTION = "tool_selection"
    TOOL_VALIDATION = "tool_validation"
    APPROVAL_GATE = "approval_gate"
    SIMULATED_EXECUTION = "simulated_execution"
    CLARIFICATION = "clarification"
    BUSINESS_ASSISTANCE = "business_assistance"
    FINAL_RESPONSE = "final_response"
    ERROR_HANDLING = "error_handling"


class ReasoningAction(str, Enum):
    """Controlled actions the reasoning node is permitted to propose."""

    SELECT_TOOL = "select_tool"
    REQUEST_CLARIFICATION = "request_clarification"
    GENERATE_RESPONSE = "generate_response"
    STOP = "stop"


class ReasoningDecisionPayload(BaseModel):
    """Structured reasoning summary proposed by the LLM (no private chain-of-thought)."""

    model_config = ConfigDict(extra="forbid")

    next_action: ReasoningAction
    decision_summary: str = Field(min_length=3, max_length=300)
    missing_fields: list[str] = Field(default_factory=list)


class AgentNodeTrace(BaseModel):
    """Safe per-node execution trace metadata."""

    model_config = ConfigDict(extra="forbid")

    node: str
    duration_ms: float = Field(ge=0.0)
    stage: str
    status: str


class AgentToolCallSummary(BaseModel):
    """Standardized tool call entry returned by POST /api/v1/ai/agent/run."""

    model_config = ConfigDict(extra="forbid")

    tool: str | None = None
    action: str | None = None
    function_name: str
    status: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    risk_level: str | None = None
    requires_approval: bool = False
    simulated_output: dict[str, Any] | None = None
    error: str | None = None
    external_execution: bool = False


class AgentApprovalSummary(BaseModel):
    """Human approval boundary details when sensitive external mutations are stopped."""

    model_config = ConfigDict(extra="forbid")

    required: bool = False
    proposed_action: str | None = None
    argument_summary: dict[str, Any] = Field(default_factory=dict)
    reason: str | None = None


class AgentObservabilityMetadata(BaseModel):
    """Safe telemetry metadata (never includes secrets, raw prompts, or customer PII)."""

    model_config = ConfigDict(extra="forbid")

    request_id: str
    iteration_count: int = Field(ge=0)
    model_invocation_count: int = Field(ge=0)
    tool_call_count: int = Field(ge=0)
    node_traces: list[AgentNodeTrace] = Field(default_factory=list)
    state_transitions: list[str] = Field(default_factory=list)
    total_latency_ms: float = Field(ge=0.0)
    usage: LLMUsageSchema | None = None
    error_category: str | None = None
    final_status: AgentStatus


class AgentRunRequest(BaseModel):
    """Request payload for POST /api/v1/ai/agent/run."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(
        ...,
        max_length=10000,
        description="Natural-language business instruction for the FlowPilot LangGraph agent.",
        examples=[
            "Read the Customer Orders sheet from demo-sheet-001 and identify duplicate order IDs."
        ],
    )
    max_iterations: int | None = Field(default=None, ge=1, le=10)
    max_tool_calls: int | None = Field(default=None, ge=1, le=10)
    max_llm_calls: int | None = Field(default=None, ge=1, le=15)


class AgentRunResponse(BaseModel):
    """Structured response payload returned by POST /api/v1/ai/agent/run."""

    status: AgentStatus
    agent: Literal["flowpilot_business_agent"] = "flowpilot_business_agent"
    framework: Literal["langgraph"] = "langgraph"
    provider: str = "gemini"
    model: str
    execution_mode: Literal["simulation"] = "simulation"
    intent: BusinessIntent
    business_objective: str
    selected_tools: list[str] = Field(default_factory=list)
    tool_calls: list[AgentToolCallSummary] = Field(default_factory=list)
    result: dict[str, Any] = Field(default_factory=dict)
    missing_information: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    approval: AgentApprovalSummary = Field(default_factory=AgentApprovalSummary)
    rag_citations: list[dict[str, Any]] = Field(default_factory=list)
    external_execution: bool = False
    response: str
    metadata: AgentObservabilityMetadata


class AgentGraphMetadataResponse(BaseModel):
    """Safe metadata describing the compiled LangGraph agent workflow."""

    status: str = "success"
    agent: Literal["flowpilot_business_agent"] = "flowpilot_business_agent"
    framework: Literal["langgraph"] = "langgraph"
    nodes: list[str]
    edges: list[dict[str, str]]
    conditional_routes: dict[str, list[str]]
    limits: dict[str, int | float]
    mermaid: str
