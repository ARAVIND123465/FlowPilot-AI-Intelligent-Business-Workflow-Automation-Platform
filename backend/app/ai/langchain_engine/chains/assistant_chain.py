from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda, RunnableSequence

from app.ai.base import LLMEmptyResponseError
from app.ai.langchain_engine.callbacks import FlowPilotObservabilityCallback
from app.ai.langchain_engine.model_factory import LangChainModelFactory, map_langchain_exception
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.schemas.langchain import LangChainAssistResponse


class BusinessAssistantChain:
    """LCEL pipeline for business workflow assistance reusing FlowPilot prompts."""

    def __init__(
        self,
        model_factory: LangChainModelFactory | None = None,
        prompt_adapter: PromptAdapter | None = None,
        output_adapter: OutputAdapter | None = None,
    ) -> None:
        self._factory = model_factory or LangChainModelFactory()
        self._prompts = prompt_adapter or PromptAdapter()
        self._outputs = output_adapter or OutputAdapter()
        self._str_parser = StrOutputParser()

    def build_runnable(
        self,
        *,
        prompt_version: str = "business_assistant_v1",
        include_examples: bool = True,
    ) -> RunnableSequence:
        """Compose a LangChain LCEL RunnableSequence: prepare | template | chat_model | capture_output."""
        chat_model = self._factory.get_chat_model()

        def prepare(inputs: dict[str, Any]) -> dict[str, str]:
            pkg = self._prompts.build_chat_prompt(
                user_instruction=inputs["instruction"],
                prompt_version=inputs.get("prompt_version", prompt_version),
                include_examples=inputs.get("include_examples", include_examples),
            )
            return pkg.variables

        def finalize_message(ai_msg: Any) -> dict[str, Any]:
            text = self._str_parser.invoke(ai_msg).strip()
            if not text:
                raise LLMEmptyResponseError()
            return {
                "text": text,
                "usage": self._outputs.extract_usage(ai_msg),
            }

        template = self._prompts._CHAT_TEMPLATE
        return RunnableSequence(
            RunnableLambda(prepare),
            template,
            chat_model,
            RunnableLambda(finalize_message),
        )

    def _to_response(
        self,
        output: dict[str, Any],
        *,
        prompt_version: str,
        callback: FlowPilotObservabilityCallback,
    ) -> LangChainAssistResponse:
        callback.record_usage_fallback(output.get("usage"))
        meta = callback.finalize(validation_status="valid")
        return LangChainAssistResponse(
            model=self._factory.config.llm.model,
            prompt_version=prompt_version,
            response=output["text"],
            metadata=meta,
        )

    async def ainvoke(
        self,
        *,
        instruction: str,
        prompt_version: str = "business_assistant_v1",
        include_examples: bool = True,
    ) -> LangChainAssistResponse:
        callback = FlowPilotObservabilityCallback(chain_name="business_assistant")
        try:
            chain = self.build_runnable(
                prompt_version=prompt_version,
                include_examples=include_examples,
            )
            result = await chain.ainvoke(
                {
                    "instruction": instruction,
                    "prompt_version": prompt_version,
                    "include_examples": include_examples,
                },
                config={"callbacks": [callback]},
            )
            return self._to_response(result, prompt_version=prompt_version, callback=callback)
        except Exception as exc:
            mapped = map_langchain_exception(exc)
            callback.error_category = mapped.code
            callback.finalize(validation_status="error")
            raise mapped from exc

    def invoke(
        self,
        *,
        instruction: str,
        prompt_version: str = "business_assistant_v1",
        include_examples: bool = True,
    ) -> LangChainAssistResponse:
        callback = FlowPilotObservabilityCallback(chain_name="business_assistant")
        try:
            chain = self.build_runnable(
                prompt_version=prompt_version,
                include_examples=include_examples,
            )
            result = chain.invoke(
                {
                    "instruction": instruction,
                    "prompt_version": prompt_version,
                    "include_examples": include_examples,
                },
                config={"callbacks": [callback]},
            )
            return self._to_response(result, prompt_version=prompt_version, callback=callback)
        except Exception as exc:
            mapped = map_langchain_exception(exc)
            callback.error_category = mapped.code
            callback.finalize(validation_status="error")
            raise mapped from exc

    def batch(
        self,
        instructions: list[str],
        *,
        prompt_version: str = "business_assistant_v1",
        include_examples: bool = True,
    ) -> list[LangChainAssistResponse]:
        """Controlled synchronous batch execution using LCEL .batch()."""
        chain = self.build_runnable(
            prompt_version=prompt_version,
            include_examples=include_examples,
        )
        inputs = [
            {
                "instruction": instr,
                "prompt_version": prompt_version,
                "include_examples": include_examples,
            }
            for instr in instructions
        ]
        try:
            outputs = chain.batch(inputs, config={"max_concurrency": 2})
        except Exception as exc:
            raise map_langchain_exception(exc) from exc

        responses: list[LangChainAssistResponse] = []
        for out in outputs:
            cb = FlowPilotObservabilityCallback(chain_name="business_assistant_batch")
            responses.append(self._to_response(out, prompt_version=prompt_version, callback=cb))
        return responses
