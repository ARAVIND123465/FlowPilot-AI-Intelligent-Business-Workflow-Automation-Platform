from pydantic import ValidationError

from app.ai.langchain_engine.model_factory import LangChainModelFactory, map_langchain_exception
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.structured_output.exceptions import (
    StructuredOutputRegenerationError,
    StructuredOutputValidationError,
)
from app.ai.tools.registry import ToolRegistry, ToolRegistryError, get_tool_registry
from app.schemas.llm import LLMUsageSchema
from app.schemas.workflow import PlanningStatus, TaskDecompositionPayload


class TaskDecomposer:
    """Uses Gemini via LangChain structured output to decompose instructions into atomic tasks."""

    def __init__(
        self,
        model_factory: LangChainModelFactory | None = None,
        prompt_adapter: PromptAdapter | None = None,
        output_adapter: OutputAdapter | None = None,
        registry: ToolRegistry | None = None,
    ) -> None:
        self._factory = model_factory or LangChainModelFactory()
        self._prompts = prompt_adapter or PromptAdapter()
        self._outputs = output_adapter or OutputAdapter()
        self._registry = registry or get_tool_registry()

    def _validate_tasks_against_registry(
        self,
        payload: TaskDecompositionPayload,
        user_instruction: str,
    ) -> TaskDecompositionPayload:
        if payload.planning_status == PlanningStatus.UNSUPPORTED:
            return payload.model_copy(update={"tasks": []})

        if not payload.tasks:
            raise StructuredOutputValidationError(
                "Task decomposition returned no workflow tasks for a supported instruction."
            )

        seen_ids: set[str] = set()
        lowered_instr = user_instruction.lower()
        sensitive_param_keys = {"spreadsheet_id", "recipient", "channel_id", "folder_id", "file_id"}

        for task in payload.tasks:
            if task.step_id in seen_ids:
                raise StructuredOutputValidationError(
                    f"Duplicate step_id '{task.step_id}' generated during task decomposition."
                )
            seen_ids.add(task.step_id)

            try:
                self._registry.validate_tool_action(task.tool.value, task.action.value)
            except ToolRegistryError as exc:
                raise StructuredOutputValidationError(str(exc)) from exc

            # Prevent invented external identifiers
            for key, val in task.parameters.items():
                if key.lower() in sensitive_param_keys and isinstance(val, str) and val.strip():
                    if val.strip().lower() not in lowered_instr:
                        raise StructuredOutputValidationError(
                            f"Task '{task.step_id}' invented ungrounded value for '{key}'."
                        )

        return payload

    async def decompose(
        self,
        *,
        instruction: str,
        max_retries: int = 1,
    ) -> tuple[TaskDecompositionPayload, LLMUsageSchema | None]:
        """Decompose a business instruction into validated atomic workflow tasks."""
        pkg = self._prompts.build_chat_prompt(
            user_instruction=instruction,
            prompt_version="workflow_decomposition_v1",
            include_examples=False,
        )
        chat_model = self._factory.get_chat_model()
        structured = chat_model.with_structured_output(
            TaskDecompositionPayload,
            method="json_schema",
            include_raw=True,
        )
        chain = pkg.chat_prompt | structured

        cumulative_usage: LLMUsageSchema | None = None
        last_err: Exception | None = None

        for attempt in range(max_retries + 1):
            vars_dict = dict(pkg.variables)
            if attempt > 0 and last_err is not None:
                vars_dict["human_content"] = (
                    f"{vars_dict['human_content']}\n\nCORRECTION: Previous output failed validation ({last_err}). "
                    "Regenerate strictly valid TaskDecompositionPayload JSON using only registered tools/actions."
                )

            try:
                raw_out = await chain.ainvoke(vars_dict)
                parsed, raw_msg, parsing_err = self._outputs.unwrap_structured_result(
                    raw_out,
                    TaskDecompositionPayload,
                )
                turn_usage = self._outputs.extract_usage(raw_msg)
                cumulative_usage = self._outputs.merge_usage(cumulative_usage, turn_usage)

                if parsing_err is not None or parsed is None:
                    raise StructuredOutputValidationError(
                        f"Structured task decomposition parse failed: {parsing_err}"
                    )

                assert isinstance(parsed, TaskDecompositionPayload)
                validated = self._validate_tasks_against_registry(parsed, instruction)
                return validated, cumulative_usage
            except (ValidationError, StructuredOutputValidationError) as exc:
                last_err = exc
                continue
            except Exception as exc:
                raise map_langchain_exception(exc) from exc

        raise StructuredOutputRegenerationError(
            "Unable to decompose business instruction into valid workflow tasks."
        ) from last_err
