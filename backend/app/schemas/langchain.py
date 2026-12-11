from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.intent import DEFAULT_INTENT_PROMPT_VERSION, IntentClassificationResult
from app.schemas.llm import LLMUsageSchema
from app.schemas.tool_calling import ToolCallingResponse
from app.schemas.workflow import WorkflowPlan

MAX_LANGCHAIN_INSTRUCTION_LENGTH = 4000


class LangChainObservabilityMetadata(BaseModel):
    """Safe observability metrics captured by FlowPilotObservabilityCallback."""

    model_config = ConfigDict(extra="forbid")

    request_id: str
    chain_name: str
    model_invocation_count: int = Field(ge=0)
    latency_ms: float = Field(ge=0.0)
    usage: LLMUsageSchema | None = None
    selected_tools: list[str] = Field(default_factory=list)
    validation_status: str
    error_category: str | None = None


class LangChainAssistRequest(BaseModel):
    """Request body for POST /api/v1/ai/langchain/assist."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(..., min_length=1, max_length=MAX_LANGCHAIN_INSTRUCTION_LENGTH)
    prompt_version: str = Field(default="business_assistant_v1", min_length=1, max_length=64)
    include_examples: bool = True

    @field_validator("instruction")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned


class LangChainAssistResponse(BaseModel):
    """Response payload for POST /api/v1/ai/langchain/assist."""

    status: str = "success"
    framework: Literal["langchain"] = "langchain"
    provider: str = "gemini"
    model: str
    chain: Literal["business_assistant"] = "business_assistant"
    prompt_version: str
    response: str
    metadata: LangChainObservabilityMetadata


class LangChainIntentRequest(BaseModel):
    """Request body for POST /api/v1/ai/langchain/intent."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(..., min_length=1, max_length=MAX_LANGCHAIN_INSTRUCTION_LENGTH)
    prompt_version: str = Field(default=DEFAULT_INTENT_PROMPT_VERSION, min_length=1, max_length=64)

    @field_validator("instruction")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned


class LangChainIntentResponse(BaseModel):
    """Response payload for POST /api/v1/ai/langchain/intent."""

    status: str = "success"
    framework: Literal["langchain"] = "langchain"
    provider: str = "gemini"
    model: str
    chain: Literal["intent_classification"] = "intent_classification"
    result: IntentClassificationResult
    metadata: LangChainObservabilityMetadata


class LangChainStructuredRequest(BaseModel):
    """Request body for POST /api/v1/ai/langchain/structured."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(..., min_length=1, max_length=MAX_LANGCHAIN_INSTRUCTION_LENGTH)
    prompt_version: str = Field(default="structured_workflow_v1", min_length=1, max_length=64)

    @field_validator("instruction")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned


class LangChainStructuredResponse(BaseModel):
    """Response payload for POST /api/v1/ai/langchain/structured."""

    status: str = "success"
    framework: Literal["langchain"] = "langchain"
    provider: str = "gemini"
    model: str
    chain: Literal["structured_workflow"] = "structured_workflow"
    schema_version: str = "1.0"
    prompt_version: str
    workflow: WorkflowPlan
    metadata: LangChainObservabilityMetadata


class LangChainToolCallRequest(BaseModel):
    """Request body for POST /api/v1/ai/langchain/tool-call."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(..., min_length=1, max_length=MAX_LANGCHAIN_INSTRUCTION_LENGTH)
    max_rounds: int | None = Field(default=None, ge=1, le=5)
    max_calls: int | None = Field(default=None, ge=1, le=10)

    @field_validator("instruction")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned


class LangChainToolCallResponse(BaseModel):
    """Response payload for POST /api/v1/ai/langchain/tool-call."""

    status: str = "success"
    framework: Literal["langchain"] = "langchain"
    provider: str = "gemini"
    model: str
    chain: Literal["tool_calling_simulation"] = "tool_calling_simulation"
    result: ToolCallingResponse
    metadata: LangChainObservabilityMetadata


class LangChainToolSelectionPreview(BaseModel):
    """Metadata returned by LangChainService.select_tools()."""

    model_config = ConfigDict(extra="forbid")

    intent_result: IntentClassificationResult
    bound_tool_names: list[str]
    tool_metadata: list[dict[str, Any]]
