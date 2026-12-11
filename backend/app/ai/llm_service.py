from collections.abc import Callable
from functools import lru_cache
from typing import Any

from app.ai.base import (
    BaseLLMProvider,
    LLMConfigurationError,
    LLMFunctionResponseInput,
    LLMFunctionTurnRequest,
    LLMFunctionTurnResult,
    LLMGenerationRequest,
    LLMGenerationResult,
)
from app.ai.config import LLMConfig, get_llm_config
from app.ai.gemini_client import GeminiLLMClient

ProviderFactory = Callable[[LLMConfig], BaseLLMProvider]

PROVIDER_FACTORIES: dict[str, ProviderFactory] = {
    "gemini": lambda cfg: GeminiLLMClient(cfg),
}


class LLMService:
    """Provider-independent LLM service orchestrating text generation."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        provider: BaseLLMProvider | None = None,
    ) -> None:
        self._config = config or get_llm_config()
        self._provider = provider or self._create_provider(self._config)

    @staticmethod
    def _create_provider(config: LLMConfig) -> BaseLLMProvider:
        factory = PROVIDER_FACTORIES.get(config.provider.lower())
        if factory is None:
            raise LLMConfigurationError(
                f"Unsupported LLM provider '{config.provider}'.",
                code="UNSUPPORTED_LLM_PROVIDER",
            )
        return factory(config)

    @property
    def provider_name(self) -> str:
        return self._provider.provider_name

    @property
    def config(self) -> LLMConfig:
        return self._config

    async def generate(
        self,
        *,
        prompt: str,
        system_instruction: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        response_mime_type: str | None = None,
        response_schema: type[Any] | dict[str, Any] | None = None,
    ) -> LLMGenerationResult:
        request = LLMGenerationRequest(
            prompt=prompt,
            system_instruction=system_instruction,
            model=model,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type=response_mime_type,
            response_schema=response_schema,
        )
        return await self._provider.generate_text(request)

    async def generate_with_tools(
        self,
        *,
        prompt: str,
        function_declarations: list[dict[str, Any]],
        system_instruction: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        conversation_state: list[Any] | None = None,
        function_responses: list[LLMFunctionResponseInput] | None = None,
    ) -> LLMFunctionTurnResult:
        request = LLMFunctionTurnRequest(
            prompt=prompt,
            function_declarations=function_declarations,
            system_instruction=system_instruction,
            model=model,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            conversation_state=list(conversation_state or []),
            function_responses=list(function_responses or []),
        )
        return await self._provider.generate_with_tools(request)


@lru_cache
def get_llm_service() -> LLMService:
    """Return a cached singleton LLMService so clients are reused across requests."""
    return LLMService()
