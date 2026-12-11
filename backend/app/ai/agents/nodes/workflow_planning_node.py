import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.ai.agents.nodes import (
    build_discovery_node,
    build_error_node,
    build_input_node,
    build_intent_node,
)
from app.ai.agents.nodes._common import make_trace
from app.ai.agents.router import route_after_input
from app.ai.agents.state import AgentState, create_initial_state
from app.ai.base import LLMError
from app.ai.langchain_engine.chains.intent_chain import IntentClassificationChain
from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.langchain_engine.prompt_adapter import PromptAdapter
from app.ai.prompts import PromptBuilder
from app.ai.structured_output.exceptions import StructuredOutputError
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.discovery import ToolDiscovery
from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.ai.workflow_planner.approval_planner import ApprovalPlanner
from app.ai.workflow_planner.dag_builder import DAGBuilder, WorkflowDAGError
from app.ai.workflow_planner.data_mapper import DataMapper
from app.ai.workflow_planner.dependency_resolver import DependencyResolver
from app.ai.workflow_planner.execution_order import ExecutionOrderGenerator
from app.ai.workflow_planner.parallel_analyzer import ParallelAnalyzer
from app.ai.workflow_planner.task_decomposer import TaskDecomposer
from app.ai.workflow_planner.validator import WorkflowValidatorEngine
from app.ai.workflow_planner.visualizer import WorkflowVisualizer
from app.core.config import Settings, get_settings
from app.schemas.agent import AgentStatus
from app.schemas.intent import BusinessIntent
from app.schemas.workflow import (
    DecomposedTask,
    DetailedWorkflowPlan,
    DetailedWorkflowStep,
    MissingInformation,
    PlannedIntegration,
    PlanningStatus,
    RetryPolicy,
    TimeoutPolicy,
    TriggerDefinition,
    TriggerType,
    WorkflowCondition,
)


class WorkflowPlanningGraphState(AgentState, total=False):
    """Extended LangGraph state carrying intermediate Task 9 planning artifacts."""

    decomposed_payload: dict[str, Any] | None
    workflow_steps_raw: list[dict[str, Any]]
    workflow_dependencies: dict[str, list[str]]
    workflow_execution_order: list[str]
    workflow_plan_dict: dict[str, Any] | None
    workflow_visualization_dict: dict[str, Any] | None


def create_planning_state(*, request_id: str, instruction: str) -> WorkflowPlanningGraphState:
    base = create_initial_state(request_id=request_id, instruction=instruction)
    return WorkflowPlanningGraphState(
        **base,
        decomposed_payload=None,
        workflow_steps_raw=[],
        workflow_dependencies={},
        workflow_execution_order=[],
        workflow_plan_dict=None,
        workflow_visualization_dict=None,
    )


def route_after_planning_intent(state: WorkflowPlanningGraphState) -> str:
    if state.get("error_info") or state.get("agent_status") == AgentStatus.FAILED.value:
        return "error_handling"
    if not state.get("is_supported", True) or state.get("primary_intent") == BusinessIntent.UNSUPPORTED.value:
        return "workflow_final_response"
    return "tool_discovery"


def route_after_decomposition(state: WorkflowPlanningGraphState) -> str:
    if state.get("error_info"):
        return "error_handling"
    payload = state.get("decomposed_payload") or {}
    if payload.get("planning_status") == PlanningStatus.UNSUPPORTED.value:
        return "workflow_final_response"
    return "workflow_generation"


def route_after_dag_validation(state: WorkflowPlanningGraphState) -> str:
    if state.get("error_info"):
        return "error_handling"
    return "approval_planning"


def build_workflow_planning_graph(
    *,
    model_factory: LangChainModelFactory | None = None,
    registry: ToolRegistry | None = None,
    settings: Settings | None = None,
) -> Any:
    """Build and compile the Section 15 LangGraph workflow planning StateGraph."""
    factory = model_factory or LangChainModelFactory()
    reg = registry or get_tool_registry()
    cfg = settings or get_settings()
    p_builder = PromptBuilder()
    p_adapter = PromptAdapter(prompt_builder=p_builder)
    o_adapter = OutputAdapter()
    discovery = ToolDiscovery(registry=reg)
    fn_builder = FunctionDeclarationBuilder(registry=reg, include_aliases=False)

    intent_chain = IntentClassificationChain(
        model_factory=factory,
        prompt_adapter=p_adapter,
        output_adapter=o_adapter,
        tool_discovery=discovery,
    )
    decomposer = TaskDecomposer(
        model_factory=factory,
        prompt_adapter=p_adapter,
        output_adapter=o_adapter,
        registry=reg,
    )
    resolver = DependencyResolver()
    order_gen = ExecutionOrderGenerator()
    approval_planner = ApprovalPlanner(registry=reg)
    data_mapper = DataMapper(registry=reg)
    parallel_analyzer = ParallelAnalyzer(registry=reg)
    validator = WorkflowValidatorEngine(
        registry=reg,
        data_mapper=data_mapper,
        approval_planner=approval_planner,
        settings=cfg,
    )

    async def task_decomposition_node(state: WorkflowPlanningGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            payload, usage = await decomposer.decompose(instruction=state["instruction"])
        except (LLMError, StructuredOutputError) as exc:
            return {
                "error_info": exc.message,
                "error_category": exc.code,
                "agent_status": AgentStatus.FAILED.value,
                **make_trace(
                    node="task_decomposition",
                    started_at=t0,
                    stage="task_decomposition",
                    status=AgentStatus.FAILED.value,
                    transition="task_decomposition->error_handling",
                ),
            }

        in_tok = state["input_tokens"] + ((usage.input_tokens or 0) if usage else 0)
        out_tok = state["output_tokens"] + ((usage.output_tokens or 0) if usage else 0)
        return {
            "decomposed_payload": payload.model_dump(),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "model_invocation_count": state["model_invocation_count"] + 1,
            **make_trace(
                node="task_decomposition",
                started_at=t0,
                stage="task_decomposition",
                status="decomposed",
                transition=f"task_decomposition->{payload.planning_status.value}",
            ),
        }

    async def workflow_generation_node(state: WorkflowPlanningGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        payload = state.get("decomposed_payload") or {}
        tasks = [DecomposedTask.model_validate(t) for t in payload.get("tasks", [])]
        steps_raw: list[dict[str, Any]] = []
        for task in tasks:
            tool_def, action_def = reg.validate_tool_action(task.tool.value, task.action.value)
            steps_raw.append(
                {
                    "step_id": task.step_id,
                    "step_name": task.step_name,
                    "description": task.description,
                    "tool": task.tool.value,
                    "action": task.action.value,
                    "parameters": dict(task.parameters),
                    "expected_output_schema": {
                        f.name: f.param_type.value for f in action_def.output_schema.fields
                    },
                    "depends_on": list(task.explicit_depends_on),
                    "input_data_references": [],
                    "condition": task.condition.model_dump() if task.condition else None,
                    "risk_level": "low",
                    "approval_requirement": {"required": False, "granted": False, "risk_level": "low", "reason": None},
                    "retry_policy": RetryPolicy(
                        supports_retry=action_def.supports_retry,
                        max_attempts=3 if action_def.supports_retry else 1,
                        backoff_seconds=2 if action_def.supports_retry else 0,
                    ).model_dump(),
                    "timeout_policy": TimeoutPolicy(timeout_seconds=30).model_dump(),
                    "implementation_status": tool_def.implementation_status.value,
                }
            )
        return {
            "workflow_steps_raw": steps_raw,
            **make_trace(
                node="workflow_generation",
                started_at=t0,
                stage="workflow_generation",
                status="generated",
                transition=f"workflow_generation->dependency_resolution(steps={len(steps_raw)})",
            ),
        }

    async def dependency_resolution_node(state: WorkflowPlanningGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        payload = state.get("decomposed_payload") or {}
        tasks = [DecomposedTask.model_validate(t) for t in payload.get("tasks", [])]
        try:
            deps = resolver.resolve(tasks)
        except WorkflowDAGError as exc:
            return {
                "error_info": str(exc),
                "error_category": "INVALID_WORKFLOW_DAG",
                "agent_status": AgentStatus.FAILED.value,
                **make_trace(
                    node="dependency_resolution",
                    started_at=t0,
                    stage="dependency_resolution",
                    status=AgentStatus.FAILED.value,
                    transition="dependency_resolution->error_handling",
                ),
            }
        updated_steps = [
            {**s, "depends_on": list(deps.get(s["step_id"], []))}
            for s in state.get("workflow_steps_raw", [])
        ]
        return {
            "workflow_dependencies": deps,
            "workflow_steps_raw": updated_steps,
            **make_trace(
                node="dependency_resolution",
                started_at=t0,
                stage="dependency_resolution",
                status="resolved",
                transition="dependency_resolution->dag_validation",
            ),
        }

    async def dag_validation_node(state: WorkflowPlanningGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        steps = state.get("workflow_steps_raw", [])
        deps = state.get("workflow_dependencies", {})
        step_ids = [s["step_id"] for s in steps]
        try:
            DAGBuilder.from_dependencies(step_ids, deps)
            order = order_gen.generate(step_ids, deps)
        except WorkflowDAGError as exc:
            return {
                "error_info": str(exc),
                "error_category": "INVALID_WORKFLOW_DAG",
                "agent_status": AgentStatus.FAILED.value,
                **make_trace(
                    node="dag_validation",
                    started_at=t0,
                    stage="dag_validation",
                    status=AgentStatus.FAILED.value,
                    transition="dag_validation->error_handling",
                ),
            }
        return {
            "workflow_execution_order": order,
            **make_trace(
                node="dag_validation",
                started_at=t0,
                stage="dag_validation",
                status="valid_dag",
                transition="dag_validation->approval_planning",
            ),
        }

    async def approval_planning_node(state: WorkflowPlanningGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        enriched: list[dict[str, Any]] = []
        for s in state.get("workflow_steps_raw", []):
            pol = approval_planner.evaluate_step_policy(s["tool"], s["action"])
            enriched.append(
                {
                    **s,
                    "risk_level": pol.risk_level,
                    "approval_requirement": pol.model_dump(),
                }
            )
        return {
            "workflow_steps_raw": enriched,
            **make_trace(
                node="approval_planning",
                started_at=t0,
                stage="approval_planning",
                status="planned",
                transition="approval_planning->workflow_validation",
            ),
        }

    async def workflow_validation_node(state: WorkflowPlanningGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        payload = state.get("decomposed_payload") or {}
        trig_type = TriggerType(payload.get("trigger_type", TriggerType.MANUAL.value))
        trigger = TriggerDefinition(
            type=trig_type,
            description=(
                "Manual workflow planning trigger."
                if trig_type == TriggerType.MANUAL
                else f"Planned '{trig_type.value}' trigger (execution capabilities not yet active)."
            ),
            execution_supported=(trig_type == TriggerType.MANUAL),
            implementation_status="planning_only" if trig_type == TriggerType.MANUAL else "planned",
        )
        steps = [DetailedWorkflowStep.model_validate(s) for s in state.get("workflow_steps_raw", [])]
        deps = state.get("workflow_dependencies", {})
        order = state.get("workflow_execution_order", [])
        mappings = data_mapper.infer_mappings(steps, deps)
        by_target: dict[str, list] = {}
        for m in mappings:
            by_target.setdefault(m.target_step, []).append(m)
        steps = [s.model_copy(update={"input_data_references": by_target.get(s.step_id, [])}) for s in steps]
        conditions = [s.condition for s in steps if s.condition is not None]
        existing_missing = [MissingInformation.model_validate(m) for m in payload.get("missing_information", [])]

        report, merged_missing = validator.validate(
            planning_status=PlanningStatus(payload.get("planning_status", PlanningStatus.PLANNED.value)),
            trigger=trigger,
            steps=steps,
            dependencies=deps,
            execution_order=order,
            data_mappings=mappings,
            conditions=conditions,
            existing_missing=existing_missing,
        )
        parallel_groups = parallel_analyzer.analyze(
            steps,
            deps,
            max_group_size=cfg.WORKFLOW_MAX_PARALLEL_GROUP_SIZE,
        )
        integrations: list[PlannedIntegration] = []
        for s in steps:
            t_def = reg.get_tool(s.tool.value)
            if t_def.required_integration:
                integ = PlannedIntegration(t_def.required_integration)
                if integ not in integrations:
                    integrations.append(integ)

        final_status = (
            PlanningStatus.CLARIFICATION_REQUIRED
            if merged_missing or not report.is_valid_draft
            else PlanningStatus.PLANNED
        )
        plan = DetailedWorkflowPlan(
            workflow_id=f"wf_{state['request_id']}",
            workflow_name=payload.get("workflow_name", "Planned Business Workflow"),
            workflow_description=payload.get("workflow_description", "Planned business workflow."),
            business_objective=payload.get("business_objective", state.get("business_objective", "Process workflow")),
            planning_status=final_status,
            trigger=trigger,
            steps=steps,
            dependencies=deps,
            execution_order=order,
            parallel_groups=parallel_groups,
            conditional_branches=conditions,
            data_mappings=mappings,
            required_integrations=integrations,
            missing_information=merged_missing,
            approval_requirements=approval_planner.aggregate_workflow_approval(steps),
            validation_results=report,
            is_executable=report.is_executable,
            external_execution=False,
        )
        vis = WorkflowVisualizer.visualize(
            steps=plan.steps,
            dependencies=plan.dependencies,
            parallel_groups=plan.parallel_groups,
            conditions=plan.conditional_branches,
        )
        return {
            "workflow_plan_dict": plan.model_dump(),
            "workflow_visualization_dict": vis.model_dump(),
            "agent_status": (
                AgentStatus.CLARIFICATION_REQUIRED.value
                if final_status == PlanningStatus.CLARIFICATION_REQUIRED
                else AgentStatus.SIMULATION_COMPLETED.value
            ),
            **make_trace(
                node="workflow_validation",
                started_at=t0,
                stage="workflow_validation",
                status="validated" if report.is_valid_draft else "invalid_draft",
                transition="workflow_validation->workflow_final_response",
            ),
        }

    async def workflow_final_response_node(state: WorkflowPlanningGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        if state.get("workflow_plan_dict") is None:
            # Unsupported branch from intent or decomposition
            reason = (
                state.get("unsupported_reason")
                or (state.get("decomposed_payload") or {}).get("notes")
                or "The requested workflow operation is unsupported."
            )
            trigger = TriggerDefinition(type=TriggerType.MANUAL, execution_supported=True)
            report, _ = validator.validate(
                planning_status=PlanningStatus.UNSUPPORTED,
                trigger=trigger,
                steps=[],
                dependencies={},
                execution_order=[],
                data_mappings=[],
                conditions=[],
            )
            unsup_plan = DetailedWorkflowPlan(
                workflow_id=f"wf_{state['request_id']}",
                workflow_name="Unsupported Workflow Request",
                workflow_description=reason,
                business_objective=state.get("business_objective") or reason,
                planning_status=PlanningStatus.UNSUPPORTED,
                trigger=trigger,
                steps=[],
                dependencies={},
                execution_order=[],
                parallel_groups=[],
                conditional_branches=[],
                data_mappings=[],
                required_integrations=[],
                missing_information=[],
                approval_requirements=approval_planner.aggregate_workflow_approval([]),
                validation_results=report,
                is_executable=False,
                external_execution=False,
            )
            return {
                "workflow_plan_dict": unsup_plan.model_dump(),
                "workflow_visualization_dict": WorkflowVisualizer.visualize(steps=[], dependencies={}).model_dump(),
                "agent_status": AgentStatus.UNSUPPORTED.value,
                "final_response": reason,
                **make_trace(
                    node="workflow_final_response",
                    started_at=t0,
                    stage="workflow_final_response",
                    status=AgentStatus.UNSUPPORTED.value,
                    transition="workflow_final_response->END(unsupported)",
                ),
            }

        plan_dict = state["workflow_plan_dict"]
        return {
            "final_response": f"Generated workflow plan '{plan_dict['workflow_name']}' ({plan_dict['planning_status']}).",
            **make_trace(
                node="workflow_final_response",
                started_at=t0,
                stage="workflow_final_response",
                status="completed",
                transition="workflow_final_response->END",
            ),
        }

    graph = StateGraph(WorkflowPlanningGraphState)
    graph.add_node("input_validation", build_input_node(p_builder))
    graph.add_node("intent_classification", build_intent_node(intent_chain))
    graph.add_node("tool_discovery", build_discovery_node(reg, discovery, fn_builder))
    graph.add_node("task_decomposition", task_decomposition_node)
    graph.add_node("workflow_generation", workflow_generation_node)
    graph.add_node("dependency_resolution", dependency_resolution_node)
    graph.add_node("dag_validation", dag_validation_node)
    graph.add_node("approval_planning", approval_planning_node)
    graph.add_node("workflow_validation", workflow_validation_node)
    graph.add_node("workflow_final_response", workflow_final_response_node)
    graph.add_node("error_handling", build_error_node())

    graph.add_edge(START, "input_validation")
    graph.add_conditional_edges(
        "input_validation",
        route_after_input,
        {"intent_classification": "intent_classification", "error_handling": "error_handling"},
    )
    graph.add_conditional_edges(
        "intent_classification",
        route_after_planning_intent,
        {
            "tool_discovery": "tool_discovery",
            "workflow_final_response": "workflow_final_response",
            "error_handling": "error_handling",
        },
    )
    graph.add_edge("tool_discovery", "task_decomposition")
    graph.add_conditional_edges(
        "task_decomposition",
        route_after_decomposition,
        {
            "workflow_generation": "workflow_generation",
            "workflow_final_response": "workflow_final_response",
            "error_handling": "error_handling",
        },
    )
    graph.add_edge("workflow_generation", "dependency_resolution")
    graph.add_conditional_edges(
        "dependency_resolution",
        lambda s: "error_handling" if s.get("error_info") else "dag_validation",
        {"dag_validation": "dag_validation", "error_handling": "error_handling"},
    )
    graph.add_conditional_edges(
        "dag_validation",
        route_after_dag_validation,
        {"approval_planning": "approval_planning", "error_handling": "error_handling"},
    )
    graph.add_edge("approval_planning", "workflow_validation")
    graph.add_edge("workflow_validation", "workflow_final_response")
    graph.add_edge("workflow_final_response", END)
    graph.add_edge("error_handling", END)

    return graph.compile(name="flowpilot_workflow_planning_graph")
