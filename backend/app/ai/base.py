from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class LLMGenerationRequest:
    """Provider-independent text or structured JSON generation request payload."""

    prompt: str
    system_instruction: str | None = None
    model: str | None = None
    temperature: float | None = None
    max_output_tokens: int | None = None
    response_mime_type: str | None = None
    response_schema: type[Any] | dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class LLMUsage:
    """Normalized token usage reported by an LLM provider."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class LLMGenerationResult:
    """Provider-independent text generation result."""

    provider: str
    model: str
    text: str
    usage: LLMUsage | None = None


@dataclass(frozen=True, slots=True)
class LLMFunctionCallCandidate:
    """Raw proposed function call extracted from a provider tool-calling response."""

    name: str
    arguments: Any = field(default_factory=dict)
    call_id: str | None = None


@dataclass(frozen=True, slots=True)
class LLMFunctionResponseInput:
    """Function response payload sent back to the LLM provider."""

    name: str
    response: dict[str, Any]
    call_id: str | None = None


@dataclass(frozen=True, slots=True)
class LLMFunctionTurnRequest:
    """Provider-independent request for a single native function-calling turn."""

    prompt: str
    function_declarations: list[dict[str, Any]]
    system_instruction: str | None = None
    model: str | None = None
    temperature: float | None = None
    max_output_tokens: int | None = None
    conversation_state: list[Any] = field(default_factory=list)
    function_responses: list[LLMFunctionResponseInput] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class LLMFunctionTurnResult:
    """Normalized turn output containing text and/or proposed function calls."""

    provider: str
    model: str
    text: str | None = None
    function_calls: list[LLMFunctionCallCandidate] = field(default_factory=list)
    usage: LLMUsage | None = None
    conversation_state: list[Any] = field(default_factory=list)
    is_empty: bool = False


class LLMError(Exception):
    """Base exception for safe, HTTP-mappable LLM errors."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class LLMConfigurationError(LLMError):
    """Raised when LLM provider configuration (e.g. API key) is missing or invalid."""

    def __init__(self, message: str, code: str = "LLM_NOT_CONFIGURED") -> None:
        super().__init__(status_code=503, code=code, message=message)


class LLMAuthenticationError(LLMError):
    """Raised when the upstream LLM provider rejects credentials."""

    def __init__(
        self,
        message: str = "LLM provider authentication failed. Please verify the configured API key.",
    ) -> None:
        super().__init__(
            status_code=502,
            code="LLM_AUTHENTICATION_ERROR",
            message=message,
        )


class LLMInvalidRequestError(LLMError):
    """Raised when the model name or generation parameters are invalid."""

    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=400,
            code="LLM_INVALID_REQUEST",
            message=message,
        )


class LLMRateLimitError(LLMError):
    """Raised when the upstream LLM provider enforces a rate or quota limit."""

    def __init__(
        self,
        message: str = "LLM rate limit exceeded. Please wait and try again shortly.",
    ) -> None:
        super().__init__(
            status_code=429,
            code="LLM_RATE_LIMIT",
            message=message,
        )


class LLMTimeoutError(LLMError):
    """Raised when the LLM request exceeds the configured timeout."""

    def __init__(
        self,
        message: str = "The LLM request timed out. Please try again.",
    ) -> None:
        super().__init__(
            status_code=504,
            code="LLM_TIMEOUT",
            message=message,
        )


class LLMNetworkError(LLMError):
    """Raised when a transport or DNS error prevents reaching the LLM provider."""

    def __init__(
        self,
        message: str = "Network error while communicating with the LLM provider.",
    ) -> None:
        super().__init__(
            status_code=502,
            code="LLM_NETWORK_ERROR",
            message=message,
        )


class LLMServiceUnavailableError(LLMError):
    """Raised when the upstream LLM provider returns a 5xx availability error."""

    def __init__(
        self,
        message: str = "The LLM provider is temporarily unavailable. Please try again later.",
    ) -> None:
        super().__init__(
            status_code=503,
            code="LLM_SERVICE_UNAVAILABLE",
            message=message,
        )


class LLMEmptyResponseError(LLMError):
    """Raised when the model returns an empty or safety-blocked response."""

    def __init__(
        self,
        message: str = "The model returned an empty or blocked response.",
    ) -> None:
        super().__init__(
            status_code=502,
            code="LLM_EMPTY_RESPONSE",
            message=message,
        )


class BaseLLMProvider(ABC):
    """Abstract interface allowing seamless switching across LLM providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifier of the backing provider (e.g., 'gemini', 'openai')."""

    @abstractmethod
    async def generate_text(
        self,
        request: LLMGenerationRequest,
    ) -> LLMGenerationResult:
        """Generate text asynchronously for the given prompt and parameters."""

    async def generate_with_tools(
        self,
        request: LLMFunctionTurnRequest,
    ) -> LLMFunctionTurnResult:
        """Run a native function-calling turn without automatic execution."""
        raise NotImplementedError(
            f"Provider '{self.provider_name}' does not support native tool calling."
        )

    async def aclose(self) -> None:
        """Release underlying HTTP/client resources if applicable."""
        return None
