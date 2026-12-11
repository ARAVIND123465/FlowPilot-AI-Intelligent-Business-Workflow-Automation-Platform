from dataclasses import dataclass

from app.ai.config import LLMConfig, get_llm_config
from app.core.config import Settings, get_settings


@dataclass(frozen=True, slots=True)
class LangChainEngineConfig:
    """Configuration for FlowPilot AI LangChain engine reusing existing app settings."""

    llm: LLMConfig
    max_tool_call_rounds: int
    max_tool_calls_per_request: int


def get_langchain_config(settings: Settings | None = None) -> LangChainEngineConfig:
    """Build LangChain configuration from existing environment settings."""
    app_settings = settings or get_settings()
    llm_cfg = get_llm_config(app_settings)
    return LangChainEngineConfig(
        llm=llm_cfg,
        max_tool_call_rounds=app_settings.MAX_TOOL_CALL_ROUNDS,
        max_tool_calls_per_request=app_settings.MAX_TOOL_CALLS_PER_REQUEST,
    )
