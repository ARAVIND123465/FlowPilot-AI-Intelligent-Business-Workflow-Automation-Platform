from typing import Any

from langchain_core.runnables import RunnableLambda, RunnableSequence
from pydantic import ValidationError

from app.ai.langchain_engine.callbacks import FlowPilotObservabilityCallback
from app.ai.langchain_engine.model_factory import LangChainModelFactory, map_langchain_exception
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.structured_output.exceptions import (
    StructuredOutputRegenerationError,
    StructuredOutputValidationError,
)
from app.ai.structured_output.validator import validate_and_enforce_workflow
from app.schemas.langchain import LangChainStructuredResponse
from app.schemas.workflow import WorkflowPlan


class StructuredWorkflowChain:
    """LCEL structured workflow chain using with_structured_output and ToolRegistry validation."""

    def __init__(
        self,
        model_factory: LangChainModelFactory | None = None,
        prompt_adapter: PromptAdapter | None = None,
        output_adapter: OutputAdapter | None = None,
    ) -> None:
        self._factory = model_factory or LangChainModelFactory()
        self._prompts = prompt_adapter or PromptAdapter()
        self._outputs = output_adapter or OutputAdapter()

    def build_runnable(self) -> RunnableSequence:
        """Build LCEL sequence: prepare | template | structured_llm."""
        chat_model = self._factory.get_chat_model()
        structured_llm = chat_model.with_structured_output(
            WorkflowPlan,
            method="json_schema",
            include_raw=True,
        )

        def prepare(inputs: dict[str, Any]) -> dict[str, str]:
            pkg = self._prompts.build_chat_prompt(
                user_instruction=inputs["instruction"],
                prompt_version=inputs.get("prompt_version", "structured_workflow_v1"),
                include_examples=False,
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
        callback: FlowPilotObservabilityCallback,
    ) -> LangChainStructuredResponse:
        parsed_plan, raw_msg, parsing_error = self._outputs.unwrap_structured_result(
            raw_result,
            WorkflowPlan,
        )
        usage = self._outputs.extract_usage(raw_msg)
        callback.record_usage_fallback(usage)

        if parsing_error is not None or parsed_plan is None:
            raise StructuredOutputValidationError(
                f"LangChain structured workflow parsing failed: {parsing_error}"
            )

        enforced_plan = validate_and_enforce_workflow(
            parsed_plan,
            user_instruction=instruction,
        )
        selected_tools = sorted({step.tool.value for step in enforced_plan.steps})
        meta = callback.finalize(
            validation_status="validated",
            selected_tools=selected_tools,
        )
        return LangChainStructuredResponse(
            model=self._factory.config.llm.model,
            schema_version=enforced_plan.schema_version,
            prompt_version=prompt_version,
            workflow=enforced_plan,
            metadata=meta,
        )

    async def ainvoke(
        self,
        *,
        instruction: str,
        prompt_version: str = "structured_workflow_v1",
        max_retries: int = 1,
    ) -> LangChainStructuredResponse:
        callback = FlowPilotObservabilityCallback(chain_name="structured_workflow")
        last_err: Exception | None = None
        for _ in range(max_retries + 1):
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

        callback.error_category = "STRUCTURED_WORKFLOW_VALIDATION_FAILED"
        callback.finalize(validation_status="validation_failed")
        raise StructuredOutputRegenerationError(
            "Unable to produce a valid workflow plan through LangChain."
        ) from last_err

    def invoke(
        self,
        *,
        instruction: str,
        prompt_version: str = "structured_workflow_v1",
    ) -> LangChainStructuredResponse:
        callback = FlowPilotObservabilityCallback(chain_name="structured_workflow")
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
                callback=callback,
            )
        except (ValidationError, StructuredOutputValidationError) as exc:
            callback.error_category = "STRUCTURED_WORKFLOW_VALIDATION_FAILED"
            callback.finalize(validation_status="validation_failed")
            raise StructuredOutputRegenerationError(
                "Unable to produce a valid workflow plan through LangChain."
            ) from exc
        except Exception as exc:
            mapped = map_langchain_exception(exc)
            callback.error_category = mapped.code
            callback.finalize(validation_status="error")
            raise mapped from exc
