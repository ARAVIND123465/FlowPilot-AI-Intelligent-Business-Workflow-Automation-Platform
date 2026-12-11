from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.ai.prompts import DEFAULT_PROMPT_VERSION
from app.schemas.llm import LLMUsageSchema

MAX_INSTRUCTION_LENGTH = 4000


class AIAssistRequest(BaseModel):
    """Incoming request body for POST /api/v1/ai/assist."""

    instruction: str = Field(
        ...,
        min_length=1,
        max_length=MAX_INSTRUCTION_LENGTH,
        description="Natural-language business instruction for the FlowPilot AI workflow assistant.",
        examples=["Read customer orders from Google Sheets and identify duplicates."],
    )
    prompt_version: str = Field(
        default=DEFAULT_PROMPT_VERSION,
        min_length=1,
        max_length=64,
        description="Versioned prompt template identifier (e.g., business_assistant_v1, workflow_planning_v1, clarification_v1).",
    )
    include_examples: bool = Field(
        default=True,
        description="Include curated few-shot examples when supported by the selected prompt template.",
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
        return cleaned or DEFAULT_PROMPT_VERSION


class AIAssistResponse(BaseModel):
    """Response payload from POST /api/v1/ai/assist."""

    status: Literal["success"] = "success"
    provider: str
    model: str
    prompt_version: str
    response: str
    usage: LLMUsageSchema | None = None
