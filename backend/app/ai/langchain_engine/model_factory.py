from google.genai import errors as genai_errors
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI

from app.ai.base import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMInvalidRequestError,
    LLMNetworkError,
    LLMRateLimitError,
    LLMServiceUnavailableError,
    LLMTimeoutError,
)
from app.ai.gemini_client import GeminiLLMClient
from app.ai.langchain_engine.config import LangChainEngineConfig, get_langchain_config


def map_langchain_exception(exc: Exception) -> LLMError:
    """Map LangChain or Google GenAI SDK exceptions into safe FlowPilot LLMError types."""
    if isinstance(exc, LLMError):
        return exc

    if isinstance(exc, genai_errors.APIError):
        mapped = GeminiLLMClient._map_api_error(exc)
        return mapped if isinstance(mapped, LLMError) else LLMServiceUnavailableError()

    exc_name = type(exc).__name__.lower()
    msg = str(exc).lower()

    if isinstance(exc, TimeoutError) or "timeout" in exc_name or "deadline" in msg:
        return LLMTimeoutError()

    if any(tok in msg for tok in ("api key", "api_key", "unauthenticated", "permission_denied", "401", "403")):
        return LLMAuthenticationError()

    if "resource_exhausted" in msg or "rate limit" in msg or "429" in msg:
        return LLMRateLimitError()

    if "404" in msg or "not_found" in msg or ("model" in msg and "invalid" in msg):
        return LLMInvalidRequestError("The configured or requested Gemini model is invalid or unavailable.")

    if isinstance(exc, OSError) or any(tok in exc_name for tok in ("connect", "network", "transport", "ssl", "dns")):
        return LLMNetworkError()

    if "503" in msg or "unavailable" in msg or "high demand" in msg:
        return LLMServiceUnavailableError()

    return LLMServiceUnavailableError(
        "The LangChain model pipeline encountered an upstream execution error."
    )


class LangChainModelFactory:
    """Reusable factory caching ChatGoogleGenerativeAI instances from existing config."""

    def __init__(
        self,
        config: LangChainEngineConfig | None = None,
        *,
        chat_model: BaseChatModel | None = None,
    ) -> None:
        self._config = config or get_langchain_config()
        self._override_model = chat_model
        self._cache: dict[tuple[str, float, int, float], BaseChatModel] = {}

    @property
    def config(self) -> LangChainEngineConfig:
        return self._config

    def get_chat_model(
        self,
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> BaseChatModel:
        """Return a cached ChatGoogleGenerativeAI model or injected test model."""
        if self._override_model is not None:
            return self._override_model

        llm_cfg = self._config.llm
        if llm_cfg.provider != "gemini":
            raise LLMConfigurationError(
                f"Unsupported LLM provider '{llm_cfg.provider}' for LangChain factory.",
                code="UNSUPPORTED_LLM_PROVIDER",
            )

        if not llm_cfg.api_key:
            raise LLMConfigurationError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in backend/.env."
            )

        model_name = (model or llm_cfg.model).strip()
        if not model_name:
            raise LLMInvalidRequestError("No Gemini model name is configured.")

        eff_temp = temperature if temperature is not None else llm_cfg.temperature
        eff_max_tokens = max_output_tokens if max_output_tokens is not None else llm_cfg.max_output_tokens
        eff_timeout = llm_cfg.timeout_seconds

        cache_key = (model_name, eff_temp, eff_max_tokens, eff_timeout)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        instance = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=llm_cfg.api_key,
            temperature=eff_temp,
            max_output_tokens=eff_max_tokens,
            timeout=eff_timeout,
            max_retries=1,
        )
        self._cache[cache_key] = instance
        return instance
