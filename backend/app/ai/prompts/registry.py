from app.ai.base import LLMInvalidRequestError
from app.ai.prompts.templates import PROMPT_TEMPLATES, PromptTemplate

DEFAULT_PROMPT_VERSION = "business_assistant_v1"


class PromptRegistry:
    """Version-controlled registry for FlowPilot AI prompt templates."""

    def __init__(
        self,
        templates: dict[str, PromptTemplate] | None = None,
        default_version: str = DEFAULT_PROMPT_VERSION,
    ) -> None:
        self._templates = templates or PROMPT_TEMPLATES
        self._default_version = default_version

    @property
    def default_version(self) -> str:
        return self._default_version

    def get(self, version: str | None = None) -> PromptTemplate:
        target = (version or self._default_version).strip()
        template = self._templates.get(target)
        if template is None:
            available = ", ".join(sorted(self._templates.keys()))
            raise LLMInvalidRequestError(
                f"Unknown prompt version '{target}'. Supported versions: {available}."
            )
        return template

    def list_versions(self) -> list[str]:
        return sorted(self._templates.keys())


_default_registry = PromptRegistry()


def get_prompt_registry() -> PromptRegistry:
    """Return the shared PromptRegistry instance."""
    return _default_registry
