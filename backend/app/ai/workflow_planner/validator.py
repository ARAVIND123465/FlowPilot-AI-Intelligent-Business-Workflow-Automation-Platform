from app.ai.tools.base import ToolImplementationStatus
from app.ai.tools.policies import is_unsupported_operation_name
from app.ai.tools.registry import ToolRegistry, ToolRegistryError, get_tool_registry
from app.ai.tools.validator import ToolValidator
from app.ai.workflow_planner.approval_planner import ApprovalPlanner
from app.ai.workflow_planner.condition_builder import ConditionBuilder
from app.ai.workflow_planner.dag_builder import DAGBuilder, WorkflowDAGError
from app.ai.workflow_planner.data_mapper import DataMapper
from app.core.config import Settings, get_settings
from app.schemas.workflow import (
    DataMappingRule,
    DetailedWorkflowStep,
    MissingInformation,
    PlanningStatus,
    TriggerDefinition,
    TriggerType,
    WorkflowCondition,
    WorkflowValidationIssue,
    WorkflowValidationReport,
)


class WorkflowValidatorEngine:
    """Deterministic validator enforcing workflow schemas, DAG rules, mappings, conditions, and limits."""

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        tool_validator: ToolValidator | None = None,
        data_mapper: DataMapper | None = None,
        approval_planner: ApprovalPlanner | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._registry = registry or get_tool_registry()
        self._tool_validator = tool_validator or ToolValidator(registry=self._registry)
        self._data_mapper = data_mapper or DataMapper(registry=self._registry)
        self._approval_planner = approval_planner or ApprovalPlanner(registry=self._registry)
        self._settings = settings or get_settings()

    def validate(
        self,
        *,
        planning_status: PlanningStatus,
        trigger: TriggerDefinition,
        steps: list[DetailedWorkflowStep],
        dependencies: dict[str, list[str]],
        execution_order: list[str],
        data_mappings: list[DataMappingRule],
        conditions: list[WorkflowCondition],
        existing_missing: list[MissingInformation] | None = None,
    ) -> tuple[WorkflowValidationReport, list[MissingInformation]]:
        """Validate workflow draft and distinguish draft validity from executability."""
        errors: list[WorkflowValidationIssue] = []
        warnings: list[WorkflowValidationIssue] = []
        missing_items = list(existing_missing or [])
        seen_missing = {(m.step_id, m.field_name.lower()) for m in missing_items}

        def add_missing(field_name: str, description: str, step_idx: int) -> None:
            key = (step_idx, field_name.lower())
            if key not in seen_missing and (None, field_name.lower()) not in seen_missing:
                seen_missing.add(key)
                missing_items.append(
                    MissingInformation(
                        field_name=field_name,
                        description=description,
                        step_id=step_idx,
                    )
                )

        if planning_status == PlanningStatus.UNSUPPORTED:
            if steps:
                errors.append(
                    WorkflowValidationIssue(
                        code="UNSUPPORTED_WORKFLOW_HAS_STEPS",
                        severity="error",
                        message="Unsupported workflow requests must not include workflow steps.",
                    )
                )
            return (
                WorkflowValidationReport(
                    is_valid_draft=len(errors) == 0,
                    is_executable=False,
                    errors=errors,
                    warnings=warnings,
                ),
                missing_items,
            )

        # 1. Size & dependency limits
        if not steps:
            errors.append(
                WorkflowValidationIssue(
                    code="EMPTY_WORKFLOW",
                    severity="error",
                    message="A workflow plan must contain at least one step.",
                )
            )
        if len(steps) > self._settings.WORKFLOW_MAX_STEPS:
            errors.append(
                WorkflowValidationIssue(
                    code="WORKFLOW_MAX_STEPS_EXCEEDED",
                    severity="error",
                    message=f"Workflow has {len(steps)} steps, exceeding limit of {self._settings.WORKFLOW_MAX_STEPS}.",
                )
            )

        total_deps = sum(len(v) for v in dependencies.values())
        if total_deps > self._settings.WORKFLOW_MAX_DEPENDENCIES:
            errors.append(
                WorkflowValidationIssue(
                    code="WORKFLOW_MAX_DEPENDENCIES_EXCEEDED",
                    severity="error",
                    message=f"Workflow defines {total_deps} dependencies, exceeding limit of {self._settings.WORKFLOW_MAX_DEPENDENCIES}.",
                )
            )

        # 2. Trigger capability warning for unimplemented triggers
        if trigger.type != TriggerType.MANUAL:
            warnings.append(
                WorkflowValidationIssue(
                    code="PLANNED_TRIGGER_ONLY",
                    severity="warning",
                    message=f"Trigger type '{trigger.type.value}' is planning metadata only; runtime triggers are not yet active.",
                )
            )

        # 3. DAG validation (duplicates, self-deps, nonexistent deps, cycles)
        step_ids = [s.step_id for s in steps]
        try:
            DAGBuilder.from_dependencies(step_ids, dependencies)
        except WorkflowDAGError as exc:
            errors.append(
                WorkflowValidationIssue(
                    code="INVALID_WORKFLOW_DAG",
                    severity="error",
                    message=str(exc),
                )
            )

        # Mapped target parameters per step (satisfied via upstream DataMapper)
        mapped_targets: dict[str, set[str]] = {}
        for rule in data_mappings:
            mapped_targets.setdefault(rule.target_step, set()).add(rule.target_parameter)

        # 4. Per-step ToolRegistry, parameter schema, unsupported, and approval checks
        any_planned_or_disabled = False
        for idx, step in enumerate(steps, start=1):
            if is_unsupported_operation_name(step.tool.value) or is_unsupported_operation_name(step.action.value):
                errors.append(
                    WorkflowValidationIssue(
                        code="UNSUPPORTED_OPERATION",
                        severity="error",
                        step_id=step.step_id,
                        message=f"Operation '{step.tool.value}.{step.action.value}' is unsupported.",
                    )
                )
                continue

            try:
                tool_def, _ = self._registry.validate_tool_action(step.tool.value, step.action.value)
            except ToolRegistryError as exc:
                errors.append(
                    WorkflowValidationIssue(
                        code="UNREGISTERED_TOOL_OR_ACTION",
                        severity="error",
                        step_id=step.step_id,
                        message=str(exc),
                    )
                )
                continue

            if tool_def.implementation_status == ToolImplementationStatus.DISABLED:
                any_planned_or_disabled = True
                errors.append(
                    WorkflowValidationIssue(
                        code="TOOL_DISABLED",
                        severity="error",
                        step_id=step.step_id,
                        message=f"Tool '{tool_def.tool_id}' is disabled.",
                    )
                )
            elif tool_def.implementation_status == ToolImplementationStatus.PLANNED:
                any_planned_or_disabled = True

            # Parameter types & missing fields check using ToolValidator(mode="suggestion")
            val_res = self._tool_validator.validate(
                tool_id=step.tool.value,
                action_id=step.action.value,
                parameters=step.parameters,
                mode="suggestion",
            )
            for issue in val_res.issues:
                if issue.code in {"PLANNED_TOOL_NOT_EXECUTABLE"}:
                    continue
                errors.append(
                    WorkflowValidationIssue(
                        code=issue.code,
                        severity="error",
                        step_id=step.step_id,
                        field=issue.field,
                        message=issue.message,
                    )
                )

            step_mapped = mapped_targets.get(step.step_id, set())
            for req_param in val_res.missing_parameters:
                if req_param not in step_mapped:
                    add_missing(
                        req_param,
                        f"Missing required parameter '{req_param}' for step '{step.step_name}' ({step.tool.value}.{step.action.value}).",
                        idx,
                    )

            # Enforce approval consistency against backend policy
            backend_policy = self._approval_planner.evaluate_step_policy(step.tool.value, step.action.value)
            if backend_policy.required and not step.approval_requirement.required:
                errors.append(
                    WorkflowValidationIssue(
                        code="APPROVAL_POLICY_BYPASS",
                        severity="error",
                        step_id=step.step_id,
                        message=f"Step '{step.step_id}' requires human approval under backend policy.",
                    )
                )

        # 5. Data mapping & condition validation
        if not errors or all(e.code != "INVALID_WORKFLOW_DAG" for e in errors):
            errors.extend(self._data_mapper.validate_mappings(data_mappings, steps, dependencies))
            errors.extend(
                ConditionBuilder.validate_conditions(
                    conditions,
                    step_ids=set(step_ids),
                    execution_order=execution_order,
                    max_conditions=self._settings.WORKFLOW_MAX_CONDITIONS,
                )
            )

        if any_planned_or_disabled and not any(e.code == "TOOL_DISABLED" for e in errors):
            warnings.append(
                WorkflowValidationIssue(
                    code="PLANNED_CAPABILITIES_ONLY",
                    severity="warning",
                    message="Tools in this workflow have implementation_status='planned'; external execution is not yet active.",
                )
            )

        if missing_items:
            warnings.append(
                WorkflowValidationIssue(
                    code="MISSING_PARAMETERS_DRAFT_ONLY",
                    severity="warning",
                    message="Workflow draft contains missing required parameters and cannot be executed until clarified.",
                )
            )

        is_valid_draft = len(errors) == 0
        is_executable = (
            is_valid_draft
            and len(missing_items) == 0
            and not any_planned_or_disabled
            and trigger.execution_supported
        )

        return (
            WorkflowValidationReport(
                is_valid_draft=is_valid_draft,
                is_executable=is_executable,
                errors=errors,
                warnings=warnings,
            ),
            missing_items,
        )
