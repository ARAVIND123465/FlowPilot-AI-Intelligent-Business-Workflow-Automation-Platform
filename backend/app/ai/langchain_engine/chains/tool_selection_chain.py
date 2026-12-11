import json
import time
import uuid
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnablePassthrough
from langchain_core.tools import StructuredTool

from app.ai.langchain_engine.callbacks import FlowPilotObservabilityCallback
from app.ai.langchain_engine.chains.intent_chain import IntentClassificationChain
from app.ai.langchain_engine.model_factory import LangChainModelFactory, map_langchain_exception
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.langchain_engine.tool_adapter import ToolAdapter
from app.ai.tool_calling.call_validator import ToolCallValidator
from app.ai.tool_calling.dispatcher import ToolDispatcher
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.discovery import ToolDiscovery
from app.schemas.intent import BusinessIntent, IntentClassificationResult
from app.schemas.langchain import LangChainToolCallResponse, LangChainToolSelectionPreview
from app.schemas.llm import LLMUsageSchema
from app.schemas.tool_calling import (
    ProposedFunctionCall,
    ToolCallingMetadata,
    ToolCallingResponse,
    ToolCallStatus,
    ToolCallValidationResult,
    ToolExecutionResult,
)


class ToolCallingChain:
    """LCEL pipeline binding candidate ToolRegistry schemas via bind_tools() in simulation mode."""

    def __init__(
        self,
        model_factory: LangChainModelFactory | None = None,
        prompt_adapter: PromptAdapter | None = None,
        output_adapter: OutputAdapter | None = None,
        tool_adapter: ToolAdapter | None = None,
        intent_chain: IntentClassificationChain | None = None,
        tool_discovery: ToolDiscovery | None = None,
        declaration_builder: FunctionDeclarationBuilder | None = None,
        dispatcher: ToolDispatcher | None = None,
    ) -> None:
        self._factory = model_factory or LangChainModelFactory()
        self._prompts = prompt_adapter or PromptAdapter()
        self._outputs = output_adapter or OutputAdapter()
        self._builder = declaration_builder or FunctionDeclarationBuilder()
        self._tool_adapter = tool_adapter or ToolAdapter(declaration_builder=self._builder)
        self._intent_chain = intent_chain or IntentClassificationChain(
            model_factory=self._factory,
            prompt_adapter=self._prompts,
            output_adapter=self._outputs,
        )
        self._discovery = tool_discovery or ToolDiscovery()
        self._dispatcher = dispatcher or ToolDispatcher(
            call_validator=ToolCallValidator(declaration_builder=self._builder)
        )

    def _select_candidate_pairs(
        self,
        instruction: str,
        classification: IntentClassificationResult,
    ) -> list[tuple[str, str]]:
        if (
            not classification.is_supported
            or classification.primary_intent in (
                BusinessIntent.UNSUPPORTED,
                BusinessIntent.GENERAL_BUSINESS_QUESTION,
            )
        ):
            return []

        candidates = self._discovery.discover(
            primary_intent=classification.primary_intent,
            secondary_intents=classification.secondary_intents,
            requested_actions=[a.action for a in classification.requested_actions],
            required_integrations=[i.value for i in classification.required_integrations],
            instruction_text=instruction,
        )

        has_sheet_ref = any(kw in instruction.lower() for kw in ("sheet", "spreadsheet", "demo-sheet"))
        has_drive_ref = any(kw in instruction.lower() for kw in ("drive", "folder", "upload"))
        has_report_ref = any(kw in instruction.lower() for kw in ("report", "summary", "summarize"))

        pairs: list[tuple[str, str]] = []
        for cand in candidates:
            if cand.tool_id == "google_drive" and has_sheet_ref and not has_drive_ref:
                continue
            for action_id in cand.actions:
                pairs.append((cand.tool_id, action_id))

        tool_ids = {t for t, _ in pairs}
        if ("data_validation" in tool_ids or has_report_ref) and "report_generator" not in tool_ids:
            pairs.append(("report_generator", "generate_summary"))
        if "google_sheets" in tool_ids and "data_validation" not in tool_ids and "order" in instruction.lower():
            pairs.append(("data_validation", "validate_records"))
            pairs.append(("data_validation", "detect_duplicates"))

        return pairs

    async def select_tools(self, instruction: str) -> LangChainToolSelectionPreview:
        """Classify intent and convert candidate tools into LangChain StructuredTools."""
        intent_resp = await self._intent_chain.ainvoke(instruction=instruction)
        classification = intent_resp.result
        pairs = self._select_candidate_pairs(instruction, classification)
        lc_tools = self._tool_adapter.build_tools_for_pairs(pairs)
        return LangChainToolSelectionPreview(
            intent_result=classification,
            bound_tool_names=[t.name for t in lc_tools],
            tool_metadata=[dict(t.metadata or {}, name=t.name) for t in lc_tools],
        )

    def _build_parallel_prep(self) -> RunnableParallel:
        """Demonstrate RunnablePassthrough & RunnableParallel for independent prompt + tool prep."""
        return RunnableParallel(
            instruction=RunnablePassthrough() | RunnableLambda(lambda d: d["instruction"]),
            prompt_pkg=RunnableLambda(
                lambda d: self._prompts.build_tool_calling_prompt(user_instruction=d["instruction"])
            ),
            lc_tools=RunnableLambda(
                lambda d: self._tool_adapter.build_tools_for_pairs(
                    self._select_candidate_pairs(d["instruction"], d["classification"])
                )
            ),
        )

    async def ainvoke(
        self,
        *,
        instruction: str,
        max_rounds: int | None = None,
        max_calls: int | None = None,
    ) -> LangChainToolCallResponse:
        t0 = time.perf_counter()
        request_id = f"lctc_{uuid.uuid4().hex[:12]}"
        callback = FlowPilotObservabilityCallback(
            chain_name="tool_calling_simulation",
            request_id=request_id,
        )

        cfg = self._factory.config
        eff_rounds = min(max_rounds or cfg.max_tool_call_rounds, cfg.max_tool_call_rounds)
        eff_calls = min(max_calls or cfg.max_tool_calls_per_request, cfg.max_tool_calls_per_request)

        # Stage 1: Classify intent via IntentClassificationChain
        intent_resp = await self._intent_chain.ainvoke(instruction=instruction)
        classification = intent_resp.result
        cumulative_usage = classification.usage

        # Stage 2: Parallel prompt adaptation & LangChain StructuredTool preparation via LCEL
        prep_chain = self._build_parallel_prep()
        prepared = await prep_chain.ainvoke(
            {"instruction": instruction, "classification": classification}
        )
        prompt_pkg = prepared["prompt_pkg"]
        lc_tools: list[StructuredTool] = prepared["lc_tools"]
        candidate_fn_names = [t.name for t in lc_tools]

        if not classification.is_supported or classification.primary_intent == BusinessIntent.UNSUPPORTED:
            reason = (
                classification.unsupported_reason
                or "This request involves an unsupported or unsafe operation and cannot invoke tools."
            )
            return self._wrap_response(
                request_id=request_id,
                start_time=t0,
                intent=classification.primary_intent,
                candidate_functions=[],
                tool_calls=[],
                rounds_executed=0,
                stopped_reason="unsupported_request",
                clarification_questions=[],
                approval_required=False,
                response_text=reason,
                usage=cumulative_usage,
                error_category="unsupported_request",
                callback=callback,
            )

        if classification.primary_intent == BusinessIntent.GENERAL_BUSINESS_QUESTION or not lc_tools:
            clarif = list(classification.clarification_questions)
            stopped = "clarification_required" if clarif else "no_tools_selected"
            msg = (
                "Additional business details are needed before selecting or simulating tools."
                if clarif
                else classification.business_objective
            )
            return self._wrap_response(
                request_id=request_id,
                start_time=t0,
                intent=classification.primary_intent,
                candidate_functions=candidate_fn_names,
                tool_calls=[],
                rounds_executed=0,
                stopped_reason=stopped,
                clarification_questions=clarif,
                approval_required=classification.requires_approval,
                response_text=msg,
                usage=cumulative_usage,
                error_category=None,
                callback=callback,
            )

        # Stage 3: Bind tools via LangChain bind_tools() and run bounded simulation rounds
        chat_model = self._factory.get_chat_model()
        bound_model = chat_model.bind_tools(lc_tools)

        messages: list[Any] = [
            SystemMessage(content=prompt_pkg.variables["system_content"]),
            HumanMessage(content=prompt_pkg.variables["human_content"]),
        ]

        tool_calls_log: list[ToolExecutionResult] = []
        clarification_questions: list[str] = list(classification.clarification_questions)
        approval_required = False
        stopped_reason = "max_rounds_reached"
        final_text = ""
        error_category: str | None = None
        rounds_executed = 0

        for _ in range(eff_rounds):
            rounds_executed += 1
            try:
                ai_msg: AIMessage = await bound_model.ainvoke(
                    messages,
                    config={"callbacks": [callback]},
                )
            except Exception as exc:
                mapped = map_langchain_exception(exc)
                callback.error_category = mapped.code
                callback.finalize(validation_status="error")
                raise mapped from exc

            turn_usage = self._outputs.extract_usage(ai_msg)
            cumulative_usage = self._outputs.merge_usage(cumulative_usage, turn_usage)
            callback.record_usage_fallback(cumulative_usage)

            raw_tool_calls = getattr(ai_msg, "tool_calls", None) or []
            text_out = self._outputs.extract_text(ai_msg)

            if not raw_tool_calls and not text_out:
                stopped_reason = "empty_model_response"
                error_category = "empty_model_response"
                final_text = "The LangChain model returned an empty response."
                break

            if not raw_tool_calls:
                stopped_reason = "final_response"
                final_text = text_out
                break

            messages.append(ai_msg)
            should_stop = False

            for tc in raw_tool_calls:
                if len(tool_calls_log) >= eff_calls:
                    stopped_reason = "max_calls_reached"
                    final_text = (
                        f"Stopped after reaching the maximum limit of {eff_calls} tool calls per request."
                    )
                    should_stop = True
                    break

                tc_name = str(tc.get("name", "")).strip()
                tc_args = tc.get("args")
                tc_id = tc.get("id") or f"call_{uuid.uuid4().hex[:8]}"

                if not isinstance(tc_args, dict):
                    err_msg = "Proposed LangChain tool call arguments must be a dictionary."
                    tool_calls_log.append(
                        ToolExecutionResult(
                            call_id=tc_id,
                            function_name=tc_name,
                            arguments={},
                            status=ToolCallStatus.FAILED,
                            validation=ToolCallValidationResult(
                                call_id=tc_id,
                                function_name=tc_name,
                                status=ToolCallStatus.FAILED,
                                is_valid=False,
                                can_simulate=False,
                                issues=[err_msg],
                            ),
                            error=err_msg,
                            external_execution=False,
                        )
                    )
                    stopped_reason = "validation_failed"
                    error_category = "malformed_arguments"
                    final_text = err_msg
                    should_stop = True
                    break

                resolved = self._builder.resolve(tc_name)
                proposed = ProposedFunctionCall(
                    call_id=tc_id,
                    function_name=tc_name,
                    arguments=dict(tc_args),
                    tool_id=resolved[0] if resolved else None,
                    action_id=resolved[1] if resolved else None,
                )
                exec_res = self._dispatcher.dispatch(proposed)
                tool_calls_log.append(exec_res)

                if exec_res.status == ToolCallStatus.UNSUPPORTED:
                    stopped_reason = "unsupported_function"
                    error_category = "unsupported_function"
                    final_text = exec_res.error or "Proposed tool call is unsupported."
                    should_stop = True
                    break

                if exec_res.status == ToolCallStatus.CLARIFICATION_REQUIRED:
                    stopped_reason = "clarification_required"
                    error_category = "missing_arguments"
                    for missing_arg in exec_res.validation.missing_arguments:
                        clarification_questions.append(
                            f"Please provide '{missing_arg}' for '{exec_res.function_name}'."
                        )
                    final_text = exec_res.error or "Missing required tool arguments."
                    should_stop = True
                    break

                if exec_res.status == ToolCallStatus.FAILED:
                    stopped_reason = "validation_failed"
                    error_category = "validation_failed"
                    final_text = exec_res.error or "Tool call validation failed."
                    should_stop = True
                    break

                if exec_res.status == ToolCallStatus.APPROVAL_REQUIRED:
                    approval_required = True
                    stopped_reason = "approval_required"
                    final_text = (
                        (exec_res.simulated_output or {}).get("message")
                        or "Human approval is required before executing this sensitive action."
                    )
                    should_stop = True
                    break

                messages.append(
                    ToolMessage(
                        tool_call_id=tc_id,
                        content=json.dumps(
                            exec_res.simulated_output or {"status": "simulated", "external_execution": False}
                        ),
                    )
                )

            if should_stop:
                break

        if not final_text:
            sim_names = [
                c.function_name for c in tool_calls_log if c.status == ToolCallStatus.SIMULATED
            ]
            final_text = (
                f"Simulated execution completed for {', '.join(sim_names)} (round limit reached; no external actions executed)."
                if sim_names
                else "LangChain tool calling loop stopped without producing a final response."
            )

        return self._wrap_response(
            request_id=request_id,
            start_time=t0,
            intent=classification.primary_intent,
            candidate_functions=candidate_fn_names,
            tool_calls=tool_calls_log,
            rounds_executed=rounds_executed,
            stopped_reason=stopped_reason,
            clarification_questions=list(dict.fromkeys(clarification_questions)),
            approval_required=approval_required,
            response_text=final_text,
            usage=cumulative_usage,
            error_category=error_category,
            callback=callback,
        )

    def _wrap_response(
        self,
        *,
        request_id: str,
        start_time: float,
        intent: BusinessIntent,
        candidate_functions: list[str],
        tool_calls: list[ToolExecutionResult],
        rounds_executed: int,
        stopped_reason: str,
        clarification_questions: list[str],
        approval_required: bool,
        response_text: str,
        usage: LLMUsageSchema | None,
        error_category: str | None,
        callback: FlowPilotObservabilityCallback,
    ) -> LangChainToolCallResponse:
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        selected_tools = sorted({tc.tool_id for tc in tool_calls if tc.tool_id})
        simulated_count = sum(1 for tc in tool_calls if tc.status == ToolCallStatus.SIMULATED)
        approval_count = sum(1 for tc in tool_calls if tc.status == ToolCallStatus.APPROVAL_REQUIRED)
        failed_count = sum(
            1
            for tc in tool_calls
            if tc.status in (ToolCallStatus.FAILED, ToolCallStatus.UNSUPPORTED, ToolCallStatus.CLARIFICATION_REQUIRED)
        )
        validation_summary = (
            f"validated={len(tool_calls) - failed_count}, blocked_or_failed={failed_count}, approval_gated={approval_count}"
        )
        simulation_summary = f"simulated={simulated_count}, approval_simulated={approval_count}, external_execution=false"

        if error_category:
            callback.error_category = error_category
        callback.record_usage_fallback(usage)
        obs_meta = callback.finalize(
            validation_status=stopped_reason,
            selected_tools=selected_tools,
        )

        result = ToolCallingResponse(
            status="success",
            execution_mode="simulation",
            intent=intent,
            candidate_functions=candidate_functions,
            tool_calls=tool_calls,
            external_execution=False,
            stopped_reason=stopped_reason,
            clarification_questions=clarification_questions,
            approval_required=approval_required,
            response=response_text,
            metadata=ToolCallingMetadata(
                request_id=request_id,
                selected_tools=selected_tools,
                candidate_functions=candidate_functions,
                rounds_executed=rounds_executed,
                tool_call_count=len(tool_calls),
                validation_summary=validation_summary,
                simulation_summary=simulation_summary,
                latency_ms=latency_ms,
                provider="gemini",
                model=self._factory.config.llm.model,
                usage=usage,
                error_category=error_category,
            ),
        )
        return LangChainToolCallResponse(
            model=self._factory.config.llm.model,
            result=result,
            metadata=obs_meta,
        )
