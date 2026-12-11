from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.llm import LLMUsageSchema
from app.schemas.workflow import WorkflowPlan

DEFAULT_STRUCTURED_PROMPT_VERSION = "structured_workflow_v1"
MAX_INSTRUCTION_LENGTH = 4000


class BusinessInstructionRequest(BaseModel):
    """Incoming request body for POST /api/v1/ai/structured."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(
        ...,
        min_length=1,
        max_length=MAX_INSTRUCTION_LENGTH,
        description="Natural-language business instruction to convert into a structured workflow plan.",
        examples=[
            "Read customer orders from Google Sheets, identify duplicates and send confirmation emails."
        ],
    )
    prompt_version: str = Field(
        default=DEFAULT_STRUCTURED_PROMPT_VERSION,
        min_length=1,
        max_length=64,
        description="Versioned structured output prompt template identifier.",
    )
    max_regeneration_attempts: int = Field(
        default=1,
        ge=0,
        le=1,
        description="Maximum number of automatic regeneration retries if model output fails validation (0 or 1).",
    )

    @field_validator("instruction")
    @classmethod
    def validate_non_empty_instruction(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned

    @field_validator("prompt_version")
    @classmethod
    def normalize_prompt_version(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned or DEFAULT_STRUCTURED_PROMPT_VERSION


class StructuredOutputResponse(BaseModel):
    """Validated structured workflow response returned by POST /api/v1/ai/structured."""

    status: Literal["success"] = "success"
    schema_version: str = "1.0"
    prompt_version: str
    provider: str
    model: str
    attempts: int = Field(ge=1, le=2)
    workflow: WorkflowPlan
    usage: LLMUsageSchema | None = None
