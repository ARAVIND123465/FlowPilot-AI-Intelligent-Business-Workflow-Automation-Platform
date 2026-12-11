from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings


class LLMConfig(BaseModel):
    """Validated provider-agnostic LLM configuration."""

    provider: str = Field(default="gemini", min_length=1)
    api_key: str | None = Field(default=None, repr=False)
    model: str = Field(default="gemini-2.5-flash", min_length=1)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_output_tokens: int = Field(default=1024, ge=1, le=8192)
    timeout_seconds: float = Field(default=30.0, gt=0.0, le=120.0)


def get_llm_config(settings: Settings | None = None) -> LLMConfig:
    """Build an LLMConfig from application settings."""
    cfg = settings or get_settings()
    api_key = cfg.GEMINI_API_KEY.strip() if cfg.GEMINI_API_KEY else None
    model = cfg.LLM_MODEL.strip() if cfg.LLM_MODEL else "gemini-2.5-flash"
    provider = cfg.LLM_PROVIDER.strip().lower() if cfg.LLM_PROVIDER else "gemini"

    return LLMConfig(
        provider=provider,
        api_key=api_key or None,
        model=model,
        temperature=cfg.LLM_TEMPERATURE,
        max_output_tokens=cfg.LLM_MAX_OUTPUT_TOKENS,
        timeout_seconds=cfg.LLM_TIMEOUT_SECONDS,
    )
