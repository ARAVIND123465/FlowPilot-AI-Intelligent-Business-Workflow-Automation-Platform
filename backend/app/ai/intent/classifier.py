from pydantic import ValidationError

from app.ai.base import LLMUsage
from app.ai.intent.entity_extractor import EntityExtractor
from app.ai.intent.intent_router import IntentRouter
from app.ai.intent.validator import validate_intent_payload
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.ai.structured_output.exceptions import (
    StructuredOutputParseError,
    StructuredOutputRegenerationError,
    StructuredOutputValidationError,
)
from app.ai.structured_output.parser import parse_json_payload
from app.ai.tools.discovery import ToolDiscovery
from app.schemas.intent import (
    DEFAULT_INTENT_PROMPT_VERSION,
    CandidateToolMetadata,
    IntentClassificationPayload,
    IntentClassificationResult,
)
from app.schemas.llm import LLMUsageSchema


def _merge_usage(
    previous: LLMUsage | None,
    current: LLMUsage | None,
) -> LLMUsage | None:
    if previous is None:
        return current
    if current is None:
        return previous
    return LLMUsage(
        input_tokens=(previous.input_tokens or 0) + (current.input_tokens or 0),
        output_tokens=(previous.output_tokens or 0) + (current.output_tokens or 0),
        total_tokens=(previous.total_tokens or 0) + (current.total_tokens or 0),
    )


class IntentClassifier:
    """LLM-based semantic intent classifier with grounded entity validation and deterministic routing."""

    def __init__(
        self,
        llm_service: LLMService | None = None,
        prompt_builder: PromptBuilder | None = None,
        entity_extractor: EntityExtractor | None = None,
        router: IntentRouter | None = None,
        tool_discovery: ToolDiscovery | None = None,
    ) -> None:
        self._llm_service = llm_service or get_llm_service()
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._entity_extractor = entity_extractor or EntityExtractor()
        self._router = router or IntentRouter()
        self._tool_discovery = tool_discovery or ToolDiscovery()

    async def classify(
        self,
        *,
        instruction: str,
        prompt_version: str = DEFAULT_INTENT_PROMPT_VERSION,
        max_regeneration_attempts: int = 1,
    ) -> IntentClassificationResult:
        """Classify a natural-language business instruction and determine routing."""
        built = self._prompt_builder.build(
            user_instruction=instruction,
            prompt_version=prompt_version,
            include_examples=True,
        )

        total_attempts = 1 + max(0, min(max_regeneration_attempts, 1))
        cumulative_usage: LLMUsage | None = None
        last_error_reason: str | None = None

        for attempt in range(1, total_attempts + 1):
            prompt_text = built.user_prompt
            if last_error_reason is not None:
                prompt_text = (
                    f"{built.user_prompt}\n\n"
                    f"CORRECTION NOTICE FOR RETRY:\n"
                    f"Your previous classification JSON failed validation: {last_error_reason}\n"
                    f"Regenerate strictly valid JSON using only supported intent names and grounded entities."
                )

            llm_result = await self._llm_service.generate(
                prompt=prompt_text,
                system_instruction=built.system_instruction,
                response_mime_type="application/json",
                response_schema=IntentClassificationPayload,
            )
            cumulative_usage = _merge_usage(cumulative_usage, llm_result.usage)

            try:
                parsed_dict = parse_json_payload(llm_result.text)
                candidate = IntentClassificationPayload.model_validate(parsed_dict)
                validated = validate_intent_payload(
                    candidate,
                    user_instruction=instruction,
                    entity_extractor=self._entity_extractor,
                )
                routing = self._router.route(validated)
                discovered = self._tool_discovery.discover(
                    primary_intent=validated.primary_intent,
                    secondary_intents=validated.secondary_intents,
                    requested_actions=[a.action for a in validated.requested_actions],
                    required_integrations=[i.value for i in validated.required_integrations],
                    instruction_text=instruction,
                )
                candidate_tools = [
                    CandidateToolMetadata(
                        tool_id=item.tool_id,
                        tool_name=item.tool_name,
                        category=item.category.value,
                        actions=item.actions,
                        implementation_status=item.implementation_status.value,
                    )
                    for item in discovered
                ]

                usage_schema = (
                    LLMUsageSchema(
                        input_tokens=cumulative_usage.input_tokens,
                        output_tokens=cumulative_usage.output_tokens,
                    )
                    if cumulative_usage is not None
                    else None
                )

                return IntentClassificationResult(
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
                    candidate_tools=candidate_tools,
                    model_confidence_estimate=validated.model_confidence_estimate,
                    prompt_version=built.prompt_version,
                    provider=llm_result.provider,
                    model=llm_result.model,
                    attempts=attempt,
                    usage=usage_schema,
                )
            except StructuredOutputParseError as exc:
                last_error_reason = exc.message
            except ValidationError as exc:
                first_err = exc.errors()[0] if exc.errors() else {}
                loc = ".".join(str(part) for part in first_err.get("loc", ()))
                msg = first_err.get("msg", "Invalid schema field.")
                last_error_reason = f"{loc}: {msg}" if loc else msg
            except StructuredOutputValidationError as exc:
                last_error_reason = exc.message

        raise StructuredOutputRegenerationError(
            "Unable to produce a valid intent classification for this instruction. Please rephrase and try again."
        )
