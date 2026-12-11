import asyncio
import logging
import time
import uuid
from functools import lru_cache
from typing import Any

from langgraph.errors import GraphRecursionError

from app.ai.agents.graph import (
    AGENT_CONDITIONAL_ROUTES,
    AGENT_GRAPH_NODES,
    compile_flowpilot_agent_graph,
    render_agent_mermaid,
)
from app.ai.agents.nodes.response_node import _summarize_simulation_results
from app.ai.agents.state import AgentState, create_initial_state
from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.core.config import Settings, get_settings
from app.schemas.agent import (
    AgentApprovalSummary,
    AgentGraphMetadataResponse,
    AgentNodeTrace,
    AgentObservabilityMetadata,
    AgentRunResponse,
    AgentStatus,
    AgentToolCallSummary,
)
from app.schemas.intent import BusinessIntent
from app.schemas.llm import LLMUsageSchema

logger = logging.getLogger(__name__)


class BusinessAgentService:
    """Service layer orchestrating compiled LangGraph agent execution with isolated request state."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        model_factory: LangChainModelFactory | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._factory = model_factory or LangChainModelFactory()
        self._compiled_graph = compile_flowpilot_agent_graph(model_factory=self._factory)

    @property
    def compiled_graph(self) -> Any:
        return self._compiled_graph

    def get_graph_metadata(self) -> AgentGraphMetadataResponse:
        """Return safe LangGraph structure metadata and Mermaid diagram."""
        graph_repr = self._compiled_graph.get_graph()
        edges = [
            {"source": str(edge.source), "target": str(edge.target), "conditional": str(bool(edge.conditional))}
            for edge in graph_repr.edges
        ]
        return AgentGraphMetadataResponse(
            nodes=list(AGENT_GRAPH_NODES),
            edges=edges,
            conditional_routes=dict(AGENT_CONDITIONAL_ROUTES),
            limits={
                "max_iterations": self._settings.AGENT_MAX_ITERATIONS,
                "max_tool_calls": self._settings.AGENT_MAX_TOOL_CALLS,
                "max_llm_calls": self._settings.AGENT_MAX_LLM_CALLS,
                "timeout_seconds": self._settings.AGENT_TIMEOUT_SECONDS,
                "recursion_limit": self._settings.AGENT_RECURSION_LIMIT,
            },
            mermaid=render_agent_mermaid(self._compiled_graph),
        )

    async def run(
        self,
        *,
        instruction: str,
        max_iterations: int | None = None,
        max_tool_calls: int | None = None,
        max_llm_calls: int | None = None,
    ) -> AgentRunResponse:
        """Execute a single isolated LangGraph agent run in deterministic simulation mode."""
        t0 = time.perf_counter()
        request_id = f"ag_{uuid.uuid4().hex[:12]}"

        eff_iter = min(
            max_iterations or self._settings.AGENT_MAX_ITERATIONS,
            self._settings.AGENT_MAX_ITERATIONS,
        )
        eff_tools = min(
            max_tool_calls or self._settings.AGENT_MAX_TOOL_CALLS,
            self._settings.AGENT_MAX_TOOL_CALLS,
        )
        eff_llm = min(
            max_llm_calls or self._settings.AGENT_MAX_LLM_CALLS,
            self._settings.AGENT_MAX_LLM_CALLS,
        )

        initial_state = create_initial_state(
            request_id=request_id,
            instruction=instruction,
            max_iterations=eff_iter,
            max_tool_calls=eff_tools,
            max_llm_calls=eff_llm,
        )

        try:
            final_state: AgentState = await asyncio.wait_for(
                self._compiled_graph.ainvoke(
                    initial_state,
                    config={"recursion_limit": self._settings.AGENT_RECURSION_LIMIT},
                ),
                timeout=self._settings.AGENT_TIMEOUT_SECONDS,
            )
        except TimeoutError:
            return self._build_fallback_error_response(
                request_id=request_id,
                start_time=t0,
                status=AgentStatus.FAILED,
                error_category="AGENT_TIMEOUT",
                message="Agent execution exceeded the configured timeout limit.",
            )
        except GraphRecursionError:
            return self._build_fallback_error_response(
                request_id=request_id,
                start_time=t0,
                status=AgentStatus.LIMIT_REACHED,
                error_category="GRAPH_RECURSION_LIMIT",
                message="Agent execution halted safely at the LangGraph recursion limit.",
            )

        return self._format_response(final_state, start_time=t0)

    def _format_response(self, state: AgentState, *, start_time: float) -> AgentRunResponse:
        total_ms = round((time.perf_counter() - start_time) * 1000, 2)
        sim_results = state.get("simulated_tool_results", [])

        tool_calls = [
            AgentToolCallSummary(
                tool=r.get("tool"),
                action=r.get("action"),
                function_name=r.get("function_name", ""),
                status=r.get("status", "simulated"),
                arguments=r.get("arguments", {}),
                risk_level=r.get("risk_level"),
                requires_approval=bool(r.get("requires_approval")),
                simulated_output=r.get("simulated_output"),
                error=r.get("error"),
                external_execution=False,
            )
            for r in sim_results
        ]

        selected_tools = sorted(
            {tc.tool for tc in tool_calls if tc.tool}
            or {c["tool_id"] for c in state.get("candidate_tools", []) if c.get("tool_id")}
        )
        terminal_status = AgentStatus(state.get("agent_status", AgentStatus.FAILED.value))
        approval_dict = state.get("approval_summary") or {}
        approval = AgentApprovalSummary(
            required=bool(approval_dict.get("required") or state.get("approval_required")),
            proposed_action=approval_dict.get("proposed_action"),
            argument_summary=approval_dict.get("argument_summary", {}),
            reason=approval_dict.get("reason"),
        )

        usage = (
            LLMUsageSchema(
                input_tokens=state["input_tokens"],
                output_tokens=state["output_tokens"],
            )
            if state["input_tokens"] > 0 or state["output_tokens"] > 0
            else None
        )

        traces = [AgentNodeTrace(**t) for t in state.get("node_traces", [])]

        logger.info(
            "agent_run_completed request_id=%s final_status=%s iterations=%d llm_calls=%d tool_calls=%d latency_ms=%.2f error_category=%s",
            state["request_id"],
            terminal_status.value,
            state["iteration_count"],
            state["model_invocation_count"],
            state["tool_call_count"],
            total_ms,
            state.get("error_category"),
        )

        return AgentRunResponse(
            status=terminal_status,
            model=self._factory.config.llm.model,
            intent=BusinessIntent(state["primary_intent"]),
            business_objective=state.get("business_objective") or "",
            selected_tools=selected_tools,
            tool_calls=tool_calls,
            result=_summarize_simulation_results(sim_results),
            missing_information=state.get("missing_information", []),
            clarification_questions=state.get("clarification_questions", []),
            approval=approval,
            rag_citations=state.get("rag_citations", []),
            external_execution=False,
            response=state.get("final_response") or "",
            metadata=AgentObservabilityMetadata(
                request_id=state["request_id"],
                iteration_count=state["iteration_count"],
                model_invocation_count=state["model_invocation_count"],
                tool_call_count=state["tool_call_count"],
                node_traces=traces,
                state_transitions=state.get("state_transitions", []),
                total_latency_ms=total_ms,
                usage=usage,
                error_category=state.get("error_category"),
                final_status=terminal_status,
            ),
        )

    def _build_fallback_error_response(
        self,
        *,
        request_id: str,
        start_time: float,
        status: AgentStatus,
        error_category: str,
        message: str,
    ) -> AgentRunResponse:
        total_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return AgentRunResponse(
            status=status,
            model=self._factory.config.llm.model,
            intent=BusinessIntent.CLARIFICATION_REQUIRED,
            business_objective="",
            external_execution=False,
            response=message,
            metadata=AgentObservabilityMetadata(
                request_id=request_id,
                iteration_count=0,
                model_invocation_count=0,
                tool_call_count=0,
                total_latency_ms=total_ms,
                error_category=error_category,
                final_status=status,
            ),
        )


@lru_cache(maxsize=1)
def get_business_agent_service() -> BusinessAgentService:
    """Return a cached BusinessAgentService compiling the StateGraph once."""
    return BusinessAgentService()
