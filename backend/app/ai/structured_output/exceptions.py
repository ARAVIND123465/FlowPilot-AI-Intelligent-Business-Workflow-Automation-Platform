from app.ai.base import LLMError


class StructuredOutputError(LLMError):
    """Base exception for structured JSON parsing and validation failures."""


class StructuredOutputParseError(StructuredOutputError):
    """Raised when model output is empty or not valid JSON."""

    def __init__(
        self,
        message: str = "The model returned malformed or non-JSON structured output.",
    ) -> None:
        super().__init__(
            status_code=502,
            code="STRUCTURED_OUTPUT_PARSE_ERROR",
            message=message,
        )


class StructuredOutputValidationError(StructuredOutputError):
    """Raised when parsed JSON violates Pydantic schema or workflow business constraints."""

    def __init__(
        self,
        message: str = "The generated workflow failed schema or business rule validation.",
    ) -> None:
        super().__init__(
            status_code=502,
            code="STRUCTURED_OUTPUT_VALIDATION_ERROR",
            message=message,
        )


class StructuredOutputRegenerationError(StructuredOutputError):
    """Raised when structured output remains invalid after automatic regeneration."""

    def __init__(
        self,
        message: str = "Unable to generate a valid structured workflow after retry. Please rephrase your instruction.",
    ) -> None:
        super().__init__(
            status_code=502,
            code="STRUCTURED_OUTPUT_REGENERATION_FAILED",
            message=message,
        )
