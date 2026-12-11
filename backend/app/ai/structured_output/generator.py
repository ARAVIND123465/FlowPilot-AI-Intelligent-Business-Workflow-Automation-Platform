from dataclasses import dataclass

from pydantic import ValidationError

from app.ai.base import LLMUsage
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.ai.structured_output.exceptions import (
    StructuredOutputParseError,
    StructuredOutputRegenerationError,
    StructuredOutputValidationError,
)
from app.ai.structured_output.parser import parse_json_payload
from app.ai.structured_output.validator import validate_and_enforce_workflow
from app.schemas.structured_output import DEFAULT_STRUCTURED_PROMPT_VERSION
from app.schemas.workflow import WorkflowPlan


@dataclass(frozen=True, slots=True)
class GeneratedWorkflowResult:
    """Validated structured workflow result plus execution metadata."""

    workflow: WorkflowPlan
    provider: str
    model: str
    prompt_version: str
    attempts: int
    usage: LLMUsage | None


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


class StructuredWorkflowGenerator:
    """Orchestrates schema-constrained workflow JSON generation, parsing, and validation."""

    def __init__(
        self,
        llm_service: LLMService | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self._llm_service = llm_service or get_llm_service()
        self._prompt_builder = prompt_builder or PromptBuilder()

    async def generate_workflow(
        self,
        *,
        instruction: str,
        prompt_version: str = DEFAULT_STRUCTURED_PROMPT_VERSION,
        max_regeneration_attempts: int = 1,
    ) -> GeneratedWorkflowResult:
        """Generate, parse, validate, and enforce constraints on a WorkflowPlan."""
        built = self._prompt_builder.build(
            user_instruction=instruction,
            prompt_version=prompt_version,
            include_examples=False,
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
                    f"Your previous JSON output failed validation: {last_error_reason}\n"
                    f"Regenerate strictly valid JSON conforming to the schema and allowlisted tools/actions."
                )

            llm_result = await self._llm_service.generate(
                prompt=prompt_text,
                system_instruction=built.system_instruction,
                response_mime_type="application/json",
                response_schema=WorkflowPlan,
            )
            cumulative_usage = _merge_usage(cumulative_usage, llm_result.usage)

            try:
                parsed_dict = parse_json_payload(llm_result.text)
                candidate_plan = WorkflowPlan.model_validate(parsed_dict)
                validated_plan = validate_and_enforce_workflow(
                    candidate_plan,
                    user_instruction=instruction,
                )
                return GeneratedWorkflowResult(
                    workflow=validated_plan,
                    provider=llm_result.provider,
                    model=llm_result.model,
                    prompt_version=built.prompt_version,
                    attempts=attempt,
                    usage=cumulative_usage,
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
            "Unable to generate a valid structured workflow plan. Please refine your business instruction and try again."
        )
