import asyncio
import time
import uuid

from app.ai.base import LLMTimeoutError
from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.ai.workflow_planner.approval_planner import ApprovalPlanner
from app.ai.workflow_planner.dag_builder import DAGBuilder
from app.ai.workflow_planner.data_mapper import DataMapper
from app.ai.workflow_planner.dependency_resolver import DependencyResolver
from app.ai.workflow_planner.execution_order import ExecutionOrderGenerator
from app.ai.workflow_planner.parallel_analyzer import ParallelAnalyzer
from app.ai.workflow_planner.task_decomposer import TaskDecomposer
from app.ai.workflow_planner.validator import WorkflowValidatorEngine
from app.ai.workflow_planner.visualizer import WorkflowVisualizer
from app.core.config import Settings, get_settings
from app.schemas.llm import LLMUsageSchema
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
    WorkflowPlanDraftInput,
    WorkflowPlanResponse,
    WorkflowValidateResponse,
    WorkflowVisualizationResult,
    WorkflowVisualizeResponse,
)


class WorkflowPlanner:
    """Coordinates decomposition, dependency resolution, DAG ordering, validation, and visualization."""

    def __init__(
        self,
        *,
        model_factory: LangChainModelFactory | None = None,
        registry: ToolRegistry | None = None,
        settings: Settings | None = None,
        decomposer: TaskDecomposer | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._factory = model_factory or LangChainModelFactory()
        self._registry = registry or get_tool_registry()
        self._decomposer = decomposer or TaskDecomposer(
            model_factory=self._factory,
            registry=self._registry,
        )
        self._resolver = DependencyResolver()
        self._order_gen = ExecutionOrderGenerator()
        self._parallel_analyzer = ParallelAnalyzer(registry=self._registry)
        self._data_mapper = DataMapper(registry=self._registry)
        self._approval_planner = ApprovalPlanner(registry=self._registry)
        self._validator = WorkflowValidatorEngine(
            registry=self._registry,
            data_mapper=self._data_mapper,
            approval_planner=self._approval_planner,
            settings=self._settings,
        )
        self._visualizer = WorkflowVisualizer()

    def _enrich_steps(
        self,
        tasks: list[DecomposedTask],
        dependencies: dict[str, list[str]],
    ) -> list[DetailedWorkflowStep]:
        steps: list[DetailedWorkflowStep] = []
        for task in tasks:
            tool_def, action_def = self._registry.validate_tool_action(
                task.tool.value,
                task.action.value,
            )
            approval_policy = self._approval_planner.evaluate_step_policy(
                task.tool.value,
                task.action.value,
            )
            expected_outputs = {
                f.name: f.param_type.value
                for f in action_def.output_schema.fields
            }
            steps.append(
                DetailedWorkflowStep(
                    step_id=task.step_id,
                    step_name=task.step_name,
                    description=task.description,
                    tool=task.tool,
                    action=task.action,
                    parameters=dict(task.parameters),
                    expected_output_schema=expected_outputs,
                    depends_on=list(dependencies.get(task.step_id, [])),
                    input_data_references=[],
                    condition=task.condition,
                    risk_level=approval_policy.risk_level,
                    approval_requirement=approval_policy,
                    retry_policy=RetryPolicy(
                        supports_retry=action_def.supports_retry,
                        max_attempts=3 if action_def.supports_retry else 1,
                        backoff_seconds=2 if action_def.supports_retry else 0,
                    ),
                    timeout_policy=TimeoutPolicy(timeout_seconds=30),
                    implementation_status=tool_def.implementation_status.value,
                )
            )
        return steps

    def assemble_workflow(
        self,
        *,
        workflow_id: str | None = None,
        workflow_name: str,
        workflow_description: str,
        business_objective: str,
        trigger: TriggerDefinition,
        planning_status: PlanningStatus,
        tasks: list[DecomposedTask],
        explicit_data_mappings: list | None = None,
        explicit_conditions: list[WorkflowCondition] | None = None,
        existing_missing: list[MissingInformation] | None = None,
    ) -> DetailedWorkflowPlan:
        """Deterministically assemble, enrich, resolve, and validate a DetailedWorkflowPlan."""
        trusted_id = workflow_id or f"wf_{uuid.uuid4().hex[:12]}"

        if planning_status == PlanningStatus.UNSUPPORTED:
            report, missing = self._validator.validate(
                planning_status=PlanningStatus.UNSUPPORTED,
                trigger=trigger,
                steps=[],
                dependencies={},
                execution_order=[],
                data_mappings=[],
                conditions=[],
                existing_missing=[],
            )
            return DetailedWorkflowPlan(
                workflow_id=trusted_id,
                workflow_name=workflow_name,
                workflow_description=workflow_description,
                business_objective=business_objective,
                planning_status=PlanningStatus.UNSUPPORTED,
                trigger=trigger,
                steps=[],
                dependencies={},
                execution_order=[],
                parallel_groups=[],
                conditional_branches=[],
                data_mappings=[],
                required_integrations=[],
                missing_information=missing,
                approval_requirements=self._approval_planner.aggregate_workflow_approval([]),
                validation_results=report,
                is_executable=False,
                external_execution=False,
            )

        # 1. Resolve explicit + data + business dependencies (raises WorkflowDAGError on cycles/bad refs)
        dependencies = self._resolver.resolve(tasks)
        step_ids = [t.step_id for t in tasks]
        execution_order = self._order_gen.generate(step_ids, dependencies)

        # 2. Enrich steps with ToolRegistry schemas, risk/approval, retry, timeout, status
        steps = self._enrich_steps(tasks, dependencies)

        # 3. Infer & merge DataMappings and attach input_data_references per step
        inferred_mappings = self._data_mapper.infer_mappings(steps, dependencies)
        all_mappings = list(explicit_data_mappings or [])
        existing_keys = {
            (m.source_step, m.source_field, m.target_step, m.target_parameter)
            for m in all_mappings
        }
        for inf in inferred_mappings:
            k = (inf.source_step, inf.source_field, inf.target_step, inf.target_parameter)
            if k not in existing_keys:
                existing_keys.add(k)
                all_mappings.append(inf)

        mappings_by_target: dict[str, list] = {}
        for m in all_mappings:
            mappings_by_target.setdefault(m.target_step, []).append(m)
        steps = [
            s.model_copy(update={"input_data_references": mappings_by_target.get(s.step_id, [])})
            for s in steps
        ]

        # 4. Collect conditions & parallel execution groups
        conditions: list[WorkflowCondition] = list(explicit_conditions or [])
        cond_ids = {c.condition_id for c in conditions}
        for step in steps:
            if step.condition and step.condition.condition_id not in cond_ids:
                cond_ids.add(step.condition.condition_id)
                conditions.append(step.condition)

        parallel_groups = self._parallel_analyzer.analyze(
            steps,
            dependencies,
            max_group_size=self._settings.WORKFLOW_MAX_PARALLEL_GROUP_SIZE,
        )

        # 5. Derive required external integrations and workflow-level approval summary
        integrations: list[PlannedIntegration] = []
        for step in steps:
            t_def = self._registry.get_tool(step.tool.value)
            if t_def.required_integration:
                integ = PlannedIntegration(t_def.required_integration)
                if integ not in integrations:
                    integrations.append(integ)

        approval_req = self._approval_planner.aggregate_workflow_approval(steps)

        # 6. Full deterministic validation
        validation_report, merged_missing = self._validator.validate(
            planning_status=planning_status,
            trigger=trigger,
            steps=steps,
            dependencies=dependencies,
            execution_order=execution_order,
            data_mappings=all_mappings,
            conditions=conditions,
            existing_missing=existing_missing,
        )

        final_status = (
            PlanningStatus.CLARIFICATION_REQUIRED
            if merged_missing or not validation_report.is_valid_draft
            else PlanningStatus.PLANNED
        )

        return DetailedWorkflowPlan(
            workflow_id=trusted_id,
            workflow_name=workflow_name,
            workflow_description=workflow_description,
            business_objective=business_objective,
            planning_status=final_status,
            trigger=trigger,
            steps=steps,
            dependencies=dependencies,
            execution_order=execution_order,
            parallel_groups=parallel_groups,
            conditional_branches=conditions,
            data_mappings=all_mappings,
            required_integrations=integrations,
            missing_information=merged_missing,
            approval_requirements=approval_req,
            validation_results=validation_report,
            is_executable=validation_report.is_executable,
            external_execution=False,
        )

    async def plan_from_instruction(
        self,
        *,
        instruction: str,
        include_visualization: bool = True,
    ) -> WorkflowPlanResponse:
        """Convert natural-language business instruction into a validated DetailedWorkflowPlan."""
        t0 = time.perf_counter()
        try:
            decomposed, usage = await asyncio.wait_for(
                self._decomposer.decompose(instruction=instruction),
                timeout=self._settings.WORKFLOW_PLANNING_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            raise LLMTimeoutError("Workflow planning exceeded configured timeout limit.") from exc

        trig_type = decomposed.trigger_type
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

        plan = self.assemble_workflow(
            workflow_name=decomposed.workflow_name,
            workflow_description=decomposed.workflow_description,
            business_objective=decomposed.business_objective,
            trigger=trigger,
            planning_status=decomposed.planning_status,
            tasks=decomposed.tasks,
            existing_missing=decomposed.missing_information,
        )

        vis: WorkflowVisualizationResult | None = None
        if include_visualization:
            vis = self._visualizer.visualize(
                steps=plan.steps,
                dependencies=plan.dependencies,
                parallel_groups=plan.parallel_groups,
                conditions=plan.conditional_branches,
            )

        return WorkflowPlanResponse(
            model=self._factory.config.llm.model,
            workflow=plan,
            visualization=vis,
            usage=usage,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )

    def validate_draft(self, draft: WorkflowPlanDraftInput) -> WorkflowValidateResponse:
        """Deterministically validate a user-supplied workflow draft (supports cycle/invalid checks)."""
        trusted_id = draft.workflow_id or f"wf_{uuid.uuid4().hex[:12]}"
        # Build raw step dependencies without auto-raising if user supplied bad/cyclic draft
        raw_deps = {t.step_id: list(t.explicit_depends_on) for t in draft.steps}
        steps: list[DetailedWorkflowStep] = []
        valid_steps = True

        for t in draft.steps:
            try:
                tool_def, action_def = self._registry.validate_tool_action(t.tool.value, t.action.value)
                app_pol = self._approval_planner.evaluate_step_policy(t.tool.value, t.action.value)
                expected_outputs = {
                    f.name: f.param_type.value for f in action_def.output_schema.fields
                }
                retry_pol = RetryPolicy(
                    supports_retry=action_def.supports_retry,
                    max_attempts=3 if action_def.supports_retry else 1,
                    backoff_seconds=2 if action_def.supports_retry else 0,
                )
                impl_status = tool_def.implementation_status.value
            except Exception:
                valid_steps = False
                app_pol = self._approval_planner.evaluate_step_policy(t.tool.value, t.action.value)
                expected_outputs = {}
                retry_pol = RetryPolicy()
                impl_status = "planned"

            steps.append(
                DetailedWorkflowStep(
                    step_id=t.step_id,
                    step_name=t.step_name,
                    description=t.description,
                    tool=t.tool,
                    action=t.action,
                    parameters=dict(t.parameters),
                    expected_output_schema=expected_outputs,
                    depends_on=list(t.explicit_depends_on),
                    condition=t.condition,
                    risk_level=app_pol.risk_level,
                    approval_requirement=app_pol,
                    retry_policy=retry_pol,
                    implementation_status=impl_status,
                )
            )

        try:
            order = DAGBuilder.from_dependencies([s.step_id for s in steps], raw_deps).topological_order()
        except Exception:
            order = [t.step_id for t in draft.steps]

        conditions = list(draft.conditional_branches)
        for s in steps:
            if s.condition and all(c.condition_id != s.condition.condition_id for c in conditions):
                conditions.append(s.condition)

        report, missing = self._validator.validate(
            planning_status=PlanningStatus.PLANNED,
            trigger=draft.trigger,
            steps=steps,
            dependencies=raw_deps,
            execution_order=order,
            data_mappings=draft.data_mappings,
            conditions=conditions,
            existing_missing=draft.missing_information,
        )

        plan = DetailedWorkflowPlan(
            workflow_id=trusted_id,
            workflow_name=draft.workflow_name,
            workflow_description=draft.workflow_description,
            business_objective=draft.business_objective,
            planning_status=(
                PlanningStatus.CLARIFICATION_REQUIRED
                if missing or not report.is_valid_draft or not valid_steps
                else PlanningStatus.PLANNED
            ),
            trigger=draft.trigger,
            steps=steps,
            dependencies=raw_deps,
            execution_order=order,
            parallel_groups=(
                self._parallel_analyzer.analyze(
                    steps,
                    raw_deps,
                    max_group_size=self._settings.WORKFLOW_MAX_PARALLEL_GROUP_SIZE,
                )
                if report.is_valid_draft and steps
                else []
            ),
            conditional_branches=conditions,
            data_mappings=draft.data_mappings,
            required_integrations=[],
            missing_information=missing,
            approval_requirements=self._approval_planner.aggregate_workflow_approval(steps),
            validation_results=report,
            is_executable=report.is_executable,
            external_execution=False,
        )
        return WorkflowValidateResponse(workflow=plan, validation_results=report)

    def visualize_draft(self, draft: WorkflowPlanDraftInput) -> WorkflowVisualizeResponse:
        """Generate safe Mermaid + React Flow visualization for a supplied workflow draft."""
        validated = self.validate_draft(draft)
        vis = self._visualizer.visualize(
            steps=validated.workflow.steps,
            dependencies=validated.workflow.dependencies,
            parallel_groups=validated.workflow.parallel_groups,
            conditions=validated.workflow.conditional_branches,
        )
        return WorkflowVisualizeResponse(
            workflow_id=validated.workflow.workflow_id,
            visualization=vis,
        )

    async def plan_via_langgraph(
        self,
        *,
        instruction: str,
        include_visualization: bool = True,
    ) -> WorkflowPlanResponse:
        """Execute the Section 15 LangGraph workflow planning graph and return WorkflowPlanResponse."""
        from app.ai.agents.nodes.workflow_planning_node import (
            build_workflow_planning_graph,
            create_planning_state,
        )
        from app.ai.base import LLMError

        t0 = time.perf_counter()
        graph = build_workflow_planning_graph(
            model_factory=self._factory,
            registry=self._registry,
            settings=self._settings,
        )
        init_state = create_planning_state(
            request_id=uuid.uuid4().hex[:12],
            instruction=instruction,
        )
        try:
            final_state = await asyncio.wait_for(
                graph.ainvoke(
                    init_state,
                    config={"recursion_limit": self._settings.AGENT_RECURSION_LIMIT},
                ),
                timeout=self._settings.WORKFLOW_PLANNING_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            raise LLMTimeoutError("Workflow planning exceeded configured timeout limit.") from exc

        if final_state.get("error_info"):
            err_code = final_state.get("error_category") or "WORKFLOW_PLANNING_ERROR"
            status_code = 429 if err_code == "LLM_RATE_LIMIT" else 503 if err_code in {"LLM_NOT_CONFIGURED", "LLM_SERVICE_UNAVAILABLE"} else 502 if err_code.startswith("LLM_") else 422
            raise LLMError(status_code=status_code, code=err_code, message=final_state["error_info"])

        plan = DetailedWorkflowPlan.model_validate(final_state["workflow_plan_dict"])
        vis = (
            WorkflowVisualizationResult.model_validate(final_state["workflow_visualization_dict"])
            if include_visualization and final_state.get("workflow_visualization_dict")
            else None
        )
        in_tok = final_state.get("input_tokens", 0)
        out_tok = final_state.get("output_tokens", 0)
        usage = (
            LLMUsageSchema(input_tokens=in_tok, output_tokens=out_tok)
            if in_tok > 0 or out_tok > 0
            else None
        )
        return WorkflowPlanResponse(
            model=self._factory.config.llm.model,
            workflow=plan,
            visualization=vis,
            usage=usage,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )
