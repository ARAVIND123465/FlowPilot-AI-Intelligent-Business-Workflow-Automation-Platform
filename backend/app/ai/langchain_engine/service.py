from functools import lru_cache

from app.ai.langchain_engine.chains.assistant_chain import BusinessAssistantChain
from app.ai.langchain_engine.chains.intent_chain import IntentClassificationChain
from app.ai.langchain_engine.chains.structured_chain import StructuredWorkflowChain
from app.ai.langchain_engine.chains.tool_selection_chain import ToolCallingChain
from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.langchain_engine.tool_adapter import ToolAdapter
from app.schemas.intent import DEFAULT_INTENT_PROMPT_VERSION
from app.schemas.langchain import (
    LangChainAssistResponse,
    LangChainIntentResponse,
    LangChainStructuredResponse,
    LangChainToolCallResponse,
    LangChainToolSelectionPreview,
)


class LangChainService:
    """Centralized service layer orchestrating reusable FlowPilot LangChain pipelines."""

    def __init__(
        self,
        model_factory: LangChainModelFactory | None = None,
        prompt_adapter: PromptAdapter | None = None,
        output_adapter: OutputAdapter | None = None,
        tool_adapter: ToolAdapter | None = None,
    ) -> None:
        self._factory = model_factory or LangChainModelFactory()
        self._prompts = prompt_adapter or PromptAdapter()
        self._outputs = output_adapter or OutputAdapter()
        self._tools = tool_adapter or ToolAdapter()

        self._assistant_chain = BusinessAssistantChain(
            model_factory=self._factory,
            prompt_adapter=self._prompts,
            output_adapter=self._outputs,
        )
        self._intent_chain = IntentClassificationChain(
            model_factory=self._factory,
            prompt_adapter=self._prompts,
            output_adapter=self._outputs,
        )
        self._structured_chain = StructuredWorkflowChain(
            model_factory=self._factory,
            prompt_adapter=self._prompts,
            output_adapter=self._outputs,
        )
        self._tool_calling_chain = ToolCallingChain(
            model_factory=self._factory,
            prompt_adapter=self._prompts,
            output_adapter=self._outputs,
            tool_adapter=self._tools,
            intent_chain=self._intent_chain,
        )

    async def generate_response(
        self,
        *,
        instruction: str,
        prompt_version: str = "business_assistant_v1",
        include_examples: bool = True,
    ) -> LangChainAssistResponse:
        return await self._assistant_chain.ainvoke(
            instruction=instruction,
            prompt_version=prompt_version,
            include_examples=include_examples,
        )

    async def classify_intent(
        self,
        *,
        instruction: str,
        prompt_version: str = DEFAULT_INTENT_PROMPT_VERSION,
    ) -> LangChainIntentResponse:
        return await self._intent_chain.ainvoke(
            instruction=instruction,
            prompt_version=prompt_version,
        )

    async def generate_structured_workflow(
        self,
        *,
        instruction: str,
        prompt_version: str = "structured_workflow_v1",
    ) -> LangChainStructuredResponse:
        return await self._structured_chain.ainvoke(
            instruction=instruction,
            prompt_version=prompt_version,
        )

    async def select_tools(
        self,
        *,
        instruction: str,
    ) -> LangChainToolSelectionPreview:
        return await self._tool_calling_chain.select_tools(instruction=instruction)

    async def simulate_tool_calls(
        self,
        *,
        instruction: str,
        max_rounds: int | None = None,
        max_calls: int | None = None,
    ) -> LangChainToolCallResponse:
        return await self._tool_calling_chain.ainvoke(
            instruction=instruction,
            max_rounds=max_rounds,
            max_calls=max_calls,
        )


@lru_cache(maxsize=1)
def get_langchain_service() -> LangChainService:
    """Return a cached LangChainService singleton reusing model factory and adapters."""
    return LangChainService()
