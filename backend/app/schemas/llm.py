from typing import Literal

from pydantic import BaseModel, Field, field_validator

MAX_PROMPT_LENGTH = 8000
MAX_SYSTEM_INSTRUCTION_LENGTH = 2000


class LLMGenerateRequest(BaseModel):
    """Incoming request body for POST /api/v1/llm/generate."""

    prompt: str = Field(
        ...,
        min_length=1,
        max_length=MAX_PROMPT_LENGTH,
        description="User prompt text to send to the configured LLM provider.",
        examples=["Explain business workflow automation in simple English."],
    )
    system_instruction: str | None = Field(
        default=None,
        max_length=MAX_SYSTEM_INSTRUCTION_LENGTH,
        description="Optional system instruction guiding model tone and behavior.",
    )
    temperature: float | None = Field(
        default=None,
        ge=0.0,
        le=2.0,
        description="Optional sampling temperature override (0.0 to 2.0).",
    )
    max_output_tokens: int | None = Field(
        default=None,
        ge=1,
        le=8192,
        description="Optional maximum output tokens override.",
    )

    @field_validator("prompt")
    @classmethod
    def validate_non_empty_prompt(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Prompt must not be empty or whitespace only.")
        return cleaned

    @field_validator("system_instruction")
    @classmethod
    def normalize_system_instruction(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class LLMUsageSchema(BaseModel):
    """Token consumption metrics returned when provided by the LLM."""

    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMGenerateResponse(BaseModel):
    """Standardized response payload from POST /api/v1/llm/generate."""

    status: Literal["success"] = "success"
    provider: str
    model: str
    response: str
    usage: LLMUsageSchema | None = None
