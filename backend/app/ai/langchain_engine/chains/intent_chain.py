from typing import Any

from langchain_core.runnables import RunnableLambda, RunnableSequence
from pydantic import ValidationError

from app.ai.intent.entity_extractor import EntityExtractor
from app.ai.intent.intent_router import IntentRouter
from app.ai.intent.validator import validate_intent_payload
from app.ai.langchain_engine.callbacks import FlowPilotObservabilityCallback
from app.ai.langchain_engine.model_factory import LangChainModelFactory, map_langchain_exception
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.structured_output.exceptions import (
    StructuredOutputRegenerationError,
    StructuredOutputValidationError,
)
from app.ai.tools.discovery import ToolDiscovery
from app.schemas.intent import (
    DEFAULT_INTENT_PROMPT_VERSION,
    CandidateToolMetadata,
    IntentClassificationPayload,
    IntentClassificationResult,
)
from app.schemas.langchain import LangChainIntentResponse


class IntentClassificationChain:
    """LCEL chain reusing FlowPilot intent taxonomy, entity grounding, and IntentRouter."""

    def __init__(
        self,
        model_factory: LangChainModelFactory | None = None,
        prompt_adapter: PromptAdapter | None = None,
        output_adapter: OutputAdapter | None = None,
        entity_extractor: EntityExtractor | None = None,
        router: IntentRouter | None = None,
        tool_discovery: ToolDiscovery | None = None,
    ) -> None:
        self._factory = model_factory or LangChainModelFactory()
        self._prompts = prompt_adapter or PromptAdapter()
        self._outputs = output_adapter or OutputAdapter()
        self._extractor = entity_extractor or EntityExtractor()
        self._router = router or IntentRouter()
        self._discovery = tool_discovery or ToolDiscovery()

    def build_runnable(self) -> RunnableSequence:
        """Build LCEL sequence: prepare | template | structured_llm | validate_and_route."""
        chat_model = self._factory.get_chat_model()
        structured_llm = chat_model.with_structured_output(
            IntentClassificationPayload,
            method="json_schema",
            include_raw=True,
        )

        def prepare(inputs: dict[str, Any]) -> dict[str, str]:
            pkg = self._prompts.build_chat_prompt(
                user_instruction=inputs["instruction"],
                prompt_version=inputs.get("prompt_version", DEFAULT_INTENT_PROMPT_VERSION),
                include_examples=True,
            )
            return pkg.variables

        return RunnableSequence(
            RunnableLambda(prepare),
            self._prompts._CHAT_TEMPLATE,
            structured_llm,
        )

    def _validate_and_finalize(
        self,
        raw_result: Any,
        *,
        instruction: str,
        prompt_version: str,
        attempts: int,
        callback: FlowPilotObservabilityCallback,
    ) -> LangChainIntentResponse:
        parsed_payload, raw_msg, parsing_error = self._outputs.unwrap_structured_result(
            raw_result,
            IntentClassificationPayload,
        )
        usage = self._outputs.extract_usage(raw_msg)
        callback.record_usage_fallback(usage)

        if parsing_error is not None or parsed_payload is None:
            raise StructuredOutputValidationError(
                f"LangChain structured intent parsing failed: {parsing_error}"
            )

        validated = validate_intent_payload(
            parsed_payload,
            user_instruction=instruction,
            entity_extractor=self._extractor,
        )
        routing = self._router.route(validated)
        discovered = self._discovery.discover(
            primary_intent=validated.primary_intent,
            secondary_intents=validated.secondary_intents,
            requested_actions=[a.action for a in validated.requested_actions],
            required_integrations=[i.value for i in validated.required_integrations],
            instruction_text=instruction,
        )
        candidates = [
            CandidateToolMetadata(
                tool_id=item.tool_id,
                tool_name=item.tool_name,
                category=item.category.value,
                actions=item.actions,
                implementation_status=item.implementation_status.value,
            )
            for item in discovered
        ]

        intent_result = IntentClassificationResult(
            status="success",
            primary_intent=validated.primary_intent,
            secondary_intents=validated.secondary_intents,
            business_objective=validated.business_objective,
            requested_actions=validated.requested_actions,
            required_integrations=validated.required_integrations,
            data_sources=validated.data_sources,
            entities=validated.entities,
            missing_information=validated.missing_information,
            clarification_questions=validated.clarification_questions,
            is_ambiguous=validated.is_ambiguous,
            requires_clarification=validated.requires_clarification,
            requires_approval=validated.requires_approval,
            is_supported=validated.is_supported,
            unsupported_reason=validated.unsupported_reason,
            next_stage=routing.next_stage,
            routing=routing,
            candidate_tools=candidates,
            model_confidence_estimate=validated.model_confidence_estimate,
            prompt_version=prompt_version,
            provider="gemini",
            model=self._factory.config.llm.model,
            attempts=attempts,
            usage=usage,
        )

        meta = callback.finalize(
            validation_status="validated",
            selected_tools=[c.tool_id for c in candidates],
        )
        return LangChainIntentResponse(
            model=self._factory.config.llm.model,
            result=intent_result,
            metadata=meta,
        )

    async def ainvoke(
        self,
        *,
        instruction: str,
        prompt_version: str = DEFAULT_INTENT_PROMPT_VERSION,
        max_retries: int = 1,
    ) -> LangChainIntentResponse:
        callback = FlowPilotObservabilityCallback(chain_name="intent_classification")
        last_err: Exception | None = None
        for attempt in range(1, max_retries + 2):
            try:
                chain = self.build_runnable()
                raw_out = await chain.ainvoke(
                    {"instruction": instruction, "prompt_version": prompt_version},
                    config={"callbacks": [callback]},
                )
                return self._validate_and_finalize(
                    raw_out,
                    instruction=instruction,
                    prompt_version=prompt_version,
                    attempts=attempt,
                    callback=callback,
                )
            except (ValidationError, StructuredOutputValidationError) as exc:
                last_err = exc
                continue
            except Exception as exc:
                mapped = map_langchain_exception(exc)
                callback.error_category = mapped.code
                callback.finalize(validation_status="error")
                raise mapped from exc

        callback.error_category = "INTENT_VALIDATION_FAILED"
        callback.finalize(validation_status="validation_failed")
        raise StructuredOutputRegenerationError(
            "Unable to classify business intent reliably through LangChain."
        ) from last_err

    def invoke(
        self,
        *,
        instruction: str,
        prompt_version: str = DEFAULT_INTENT_PROMPT_VERSION,
    ) -> LangChainIntentResponse:
        callback = FlowPilotObservabilityCallback(chain_name="intent_classification")
        try:
            chain = self.build_runnable()
            raw_out = chain.invoke(
                {"instruction": instruction, "prompt_version": prompt_version},
                config={"callbacks": [callback]},
            )
            return self._validate_and_finalize(
                raw_out,
                instruction=instruction,
                prompt_version=prompt_version,
                attempts=1,
                callback=callback,
            )
        except (ValidationError, StructuredOutputValidationError) as exc:
            callback.error_category = "INTENT_VALIDATION_FAILED"
            callback.finalize(validation_status="validation_failed")
            raise StructuredOutputRegenerationError(
                "Unable to classify business intent reliably through LangChain."
            ) from exc
        except Exception as exc:
            mapped = map_langchain_exception(exc)
            callback.error_category = mapped.code
            callback.finalize(validation_status="error")
            raise mapped from exc

    def batch(
        self,
        instructions: list[str],
        *,
        prompt_version: str = DEFAULT_INTENT_PROMPT_VERSION,
    ) -> list[LangChainIntentResponse]:
        chain = self.build_runnable()
        inputs = [{"instruction": i, "prompt_version": prompt_version} for i in instructions]
        try:
            raw_outputs = chain.batch(inputs, config={"max_concurrency": 2})
        except Exception as exc:
            raise map_langchain_exception(exc) from exc

        results: list[LangChainIntentResponse] = []
        for instr, raw in zip(instructions, raw_outputs, strict=True):
            cb = FlowPilotObservabilityCallback(chain_name="intent_classification_batch")
            results.append(
                self._validate_and_finalize(
                    raw,
                    instruction=instr,
                    prompt_version=prompt_version,
                    attempts=1,
                    callback=cb,
                )
            )
        return results
