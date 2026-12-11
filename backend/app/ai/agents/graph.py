from typing import Any

from langgraph.graph import END, START, StateGraph

from app.ai.agents.nodes import (
    build_approval_node,
    build_business_assistance_node,
    build_clarification_node,
    build_discovery_node,
    build_error_node,
    build_execution_node,
    build_input_node,
    build_intent_node,
    build_reasoning_node,
    build_response_node,
    build_retrieval_node,
    build_tool_selection_node,
    build_unsupported_node,
    build_validation_node,
)
from app.ai.agents.router import (
    route_after_discovery,
    route_after_execution,
    route_after_input,
    route_after_intent,
    route_after_reasoning,
    route_after_retrieval,
    route_after_tool_selection,
    route_after_validation,
)
from app.ai.agents.state import AgentState
from app.ai.langchain_engine.chains.assistant_chain import BusinessAssistantChain
from app.ai.langchain_engine.chains.intent_chain import IntentClassificationChain
from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.langchain_engine.tool_adapter import ToolAdapter
from app.ai.prompts import PromptBuilder
from app.ai.tool_calling.call_validator import ToolCallValidator
from app.ai.tool_calling.dispatcher import ToolDispatcher
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.discovery import ToolDiscovery
from app.ai.tools.registry import ToolRegistry, get_tool_registry

AGENT_GRAPH_NODES: list[str] = [
    "input_validation",
    "intent_classification",
    "knowledge_retrieval",
    "tool_discovery",
    "reasoning",
    "tool_selection",
    "tool_validation",
    "approval",
    "execution",
    "clarification",
    "business_assistance",
    "unsupported_request",
    "response",
    "error_handling",
]

AGENT_CONDITIONAL_ROUTES: dict[str, list[str]] = {
    "input_validation": ["intent_classification", "error_handling"],
    "intent_classification": [
        "knowledge_retrieval",
        "tool_discovery",
        "clarification",
        "business_assistance",
        "unsupported_request",
        "error_handling",
    ],
    "knowledge_retrieval": ["business_assistance", "tool_discovery", "error_handling"],
    "tool_discovery": ["reasoning", "clarification", "error_handling"],
    "reasoning": ["tool_selection", "clarification", "response", "error_handling"],
    "tool_selection": ["tool_validation", "clarification", "response", "error_handling"],
    "tool_validation": ["approval", "execution", "clarification", "response", "error_handling"],
    "execution": ["reasoning", "response", "error_handling"],
}


def compile_flowpilot_agent_graph(
    *,
    model_factory: LangChainModelFactory | None = None,
    registry: ToolRegistry | None = None,
    prompt_builder: PromptBuilder | None = None,
) -> Any:
    """Build and compile the FlowPilot LangGraph business automation StateGraph."""
    factory = model_factory or LangChainModelFactory()
    reg = registry or get_tool_registry()
    p_builder = prompt_builder or PromptBuilder()
    p_adapter = PromptAdapter(prompt_builder=p_builder)
    o_adapter = OutputAdapter()
    fn_builder = FunctionDeclarationBuilder(registry=reg, include_aliases=False)
    fn_builder_all = FunctionDeclarationBuilder(registry=reg, include_aliases=True)
    t_adapter = ToolAdapter(registry=reg, declaration_builder=fn_builder)
    discovery = ToolDiscovery(registry=reg)
    call_validator = ToolCallValidator(registry=reg, declaration_builder=fn_builder_all)
    dispatcher = ToolDispatcher(call_validator=call_validator)

    intent_chain = IntentClassificationChain(
        model_factory=factory,
        prompt_adapter=p_adapter,
        output_adapter=o_adapter,
        tool_discovery=discovery,
    )
    assistant_chain = BusinessAssistantChain(
        model_factory=factory,
        prompt_adapter=p_adapter,
        output_adapter=o_adapter,
    )

    builder = StateGraph(AgentState)

    builder.add_node("input_validation", build_input_node(p_builder))
    builder.add_node("intent_classification", build_intent_node(intent_chain))
    builder.add_node("knowledge_retrieval", build_retrieval_node())
    builder.add_node("tool_discovery", build_discovery_node(reg, discovery, fn_builder))
    builder.add_node("reasoning", build_reasoning_node(factory, o_adapter))
    builder.add_node(
        "tool_selection",
        build_tool_selection_node(factory, t_adapter, fn_builder, p_adapter, o_adapter),
    )
    builder.add_node("tool_validation", build_validation_node(call_validator, fn_builder_all))
    builder.add_node("approval", build_approval_node())
    builder.add_node("execution", build_execution_node(dispatcher))
    builder.add_node("clarification", build_clarification_node())
    builder.add_node("business_assistance", build_business_assistance_node(assistant_chain))
    builder.add_node("unsupported_request", build_unsupported_node())
    builder.add_node("response", build_response_node())
    builder.add_node("error_handling", build_error_node())

    builder.add_edge(START, "input_validation")

    builder.add_conditional_edges(
        "input_validation",
        route_after_input,
        {
            "intent_classification": "intent_classification",
            "error_handling": "error_handling",
        },
    )
    builder.add_conditional_edges(
        "intent_classification",
        route_after_intent,
        {
            "knowledge_retrieval": "knowledge_retrieval",
            "tool_discovery": "tool_discovery",
            "clarification": "clarification",
            "business_assistance": "business_assistance",
            "unsupported_request": "unsupported_request",
            "error_handling": "error_handling",
        },
    )
    builder.add_conditional_edges(
        "knowledge_retrieval",
        route_after_retrieval,
        {
            "business_assistance": "business_assistance",
            "tool_discovery": "tool_discovery",
            "error_handling": "error_handling",
        },
    )
    builder.add_conditional_edges(
        "tool_discovery",
        route_after_discovery,
        {
            "reasoning": "reasoning",
            "clarification": "clarification",
            "error_handling": "error_handling",
        },
    )
    builder.add_conditional_edges(
        "reasoning",
        route_after_reasoning,
        {
            "tool_selection": "tool_selection",
            "clarification": "clarification",
            "response": "response",
            "error_handling": "error_handling",
        },
    )
    builder.add_conditional_edges(
        "tool_selection",
        route_after_tool_selection,
        {
            "tool_validation": "tool_validation",
            "clarification": "clarification",
            "response": "response",
            "error_handling": "error_handling",
        },
    )
    builder.add_conditional_edges(
        "tool_validation",
        route_after_validation,
        {
            "approval": "approval",
            "execution": "execution",
            "clarification": "clarification",
            "response": "response",
            "error_handling": "error_handling",
        },
    )
    builder.add_conditional_edges(
        "execution",
        route_after_execution,
        {
            "reasoning": "reasoning",
            "response": "response",
            "error_handling": "error_handling",
        },
    )

    builder.add_edge("approval", "response")
    builder.add_edge("clarification", "response")
    builder.add_edge("business_assistance", "response")
    builder.add_edge("unsupported_request", "response")
    builder.add_edge("response", END)
    builder.add_edge("error_handling", END)

    return builder.compile(name="flowpilot_business_agent")


def render_agent_mermaid(compiled_graph: Any) -> str:
    """Render the Mermaid workflow representation using LangGraph's built-in visualizer."""
    return compiled_graph.get_graph().draw_mermaid()
