from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.intent import BusinessIntent
from app.schemas.llm import LLMUsageSchema

MAX_TOOL_CALL_INSTRUCTION_LENGTH = 4000


class ToolCallStatus(str, Enum):
    """Lifecycle status for a proposed or simulated tool call."""

    PROPOSED = "proposed"
    VALIDATED = "validated"
    CLARIFICATION_REQUIRED = "clarification_required"
    APPROVAL_REQUIRED = "approval_required"
    SIMULATED = "simulated"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"


class FunctionDeclarationSchema(BaseModel):
    """Gemini-compatible function declaration derived from ToolRegistry."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=3, max_length=400)
    parameters: dict[str, Any]
    tool_id: str
    action_id: str
    implementation_status: str
    requires_approval: bool


class ProposedFunctionCall(BaseModel):
    """Single function call extracted from a native LLM tool-calling response."""

    model_config = ConfigDict(extra="forbid")

    call_id: str | None = None
    function_name: str = Field(min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    tool_id: str | None = None
    action_id: str | None = None


class ToolCallValidationResult(BaseModel):
    """Deterministic validation result for a proposed LLM function call."""

    model_config = ConfigDict(extra="forbid")

    call_id: str | None = None
    function_name: str
    tool_id: str | None = None
    action_id: str | None = None
    status: ToolCallStatus
    is_valid: bool
    can_simulate: bool
    missing_arguments: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    risk_level: str | None = None
    requires_approval: bool = False
    implementation_status: str | None = None


class ToolExecutionResult(BaseModel):
    """Result record for a validated and/or simulated function call."""

    model_config = ConfigDict(extra="forbid")

    call_id: str | None = None
    function_name: str
    tool_id: str | None = None
    action_id: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: ToolCallStatus
    validation: ToolCallValidationResult
    simulated_output: dict[str, Any] | None = None
    error: str | None = None
    external_execution: bool = False


class ToolCallingRequest(BaseModel):
    """Incoming request body for POST /api/v1/ai/tool-call."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(
        ...,
        min_length=1,
        max_length=MAX_TOOL_CALL_INSTRUCTION_LENGTH,
        description="Natural-language business instruction for tool selection and simulation.",
        examples=[
            "Read the Customer Orders sheet from spreadsheet demo-sheet-001 and identify duplicate order IDs."
        ],
    )
    max_rounds: int | None = Field(default=None, ge=1, le=5)
    max_calls: int | None = Field(default=None, ge=1, le=10)

    @field_validator("instruction")
    @classmethod
    def validate_non_empty_instruction(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned


class ToolCallingMetadata(BaseModel):
    """Safe execution & observability metadata (never contains credentials or sensitive args)."""

    model_config = ConfigDict(extra="forbid")

    request_id: str
    selected_tools: list[str] = Field(default_factory=list)
    candidate_functions: list[str] = Field(default_factory=list)
    rounds_executed: int = Field(ge=0)
    tool_call_count: int = Field(ge=0)
    validation_summary: str
    simulation_summary: str
    latency_ms: float
    provider: str
    model: str
    usage: LLMUsageSchema | None = None
    error_category: str | None = None


class ToolCallingResponse(BaseModel):
    """Public API response returned by POST /api/v1/ai/tool-call."""

    status: str = "success"
    execution_mode: Literal["simulation"] = "simulation"
    intent: BusinessIntent
    candidate_functions: list[str] = Field(default_factory=list)
    tool_calls: list[ToolExecutionResult] = Field(default_factory=list)
    external_execution: bool = False
    stopped_reason: str
    clarification_questions: list[str] = Field(default_factory=list)
    approval_required: bool = False
    response: str
    metadata: ToolCallingMetadata
