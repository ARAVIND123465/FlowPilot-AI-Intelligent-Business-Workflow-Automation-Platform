from dataclasses import dataclass
from typing import Any

from app.ai.workflow_planner.dag_builder import DAGBuilder, WorkflowDAGError
from app.execution.condition_evaluator import ConditionEvaluator
from app.execution.state_manager import StepStatus
from app.schemas.workflow import (
    DataMappingRule,
    DetailedWorkflowPlan,
    DetailedWorkflowStep,
)


class RuntimeMappingError(Exception):
    """Raised when required upstream data mapping values are missing at runtime."""


@dataclass
class ReadinessEvaluation:
    """Categorizes pending workflow steps into runnable, skipped, or blocked batches."""

    ready_steps: list[DetailedWorkflowStep]
    skip_reasons: dict[str, str]


class DependencyManager:
    """Validates DAG acyclicity, evaluates step readiness, conditions, and runtime data mappings."""

    @staticmethod
    def validate_plan_dependencies(plan: DetailedWorkflowPlan) -> None:
        try:
            step_ids = [s.step_id for s in plan.steps]
            deps = {s.step_id: list(plan.dependencies.get(s.step_id, s.depends_on)) for s in plan.steps}
            DAGBuilder.from_dependencies(step_ids=step_ids, dependencies=deps)
        except WorkflowDAGError as exc:
            raise RuntimeMappingError(f"Invalid workflow DAG dependencies: {exc}") from exc

    @staticmethod
    def evaluate_step_readiness(
        *,
        plan: DetailedWorkflowPlan,
        step_statuses: dict[str, str],
        step_outputs: dict[str, dict[str, Any]],
    ) -> ReadinessEvaluation:
        """Inspect pending steps and identify steps ready to run vs steps to skip cleanly."""
        disabled_steps: dict[str, str] = {}
        for cond in plan.conditional_branches:
            src_status = step_statuses.get(cond.source_step)
            if src_status == StepStatus.COMPLETED.value:
                res = ConditionEvaluator.evaluate(condition=cond, step_outputs=step_outputs)
                inactive = cond.false_branch_steps if res else cond.true_branch_steps
                for target in inactive:
                    disabled_steps[target] = (
                        f"Conditional branch '{cond.condition_id}' evaluated to {res}."
                    )
            elif src_status in {
                StepStatus.FAILED.value,
                StepStatus.SKIPPED.value,
                StepStatus.CANCELLED.value,
            }:
                for target in (*cond.true_branch_steps, *cond.false_branch_steps):
                    disabled_steps[target] = (
                        f"Condition source step '{cond.source_step}' did not complete ({src_status})."
                    )

        ready: list[DetailedWorkflowStep] = []
        skips: dict[str, str] = {}

        for step in plan.steps:
            sid = step.step_id
            cur_status = step_statuses.get(sid, StepStatus.PENDING.value)
            if cur_status not in {StepStatus.PENDING.value, StepStatus.READY.value}:
                continue

            if sid in disabled_steps:
                skips[sid] = disabled_steps[sid]
                continue

            deps = plan.dependencies.get(sid, step.depends_on)
            failed_or_cancelled = [
                d
                for d in deps
                if step_statuses.get(d) in {StepStatus.FAILED.value, StepStatus.CANCELLED.value}
            ]
            if failed_or_cancelled:
                skips[sid] = f"Upstream dependency failed/cancelled: {', '.join(failed_or_cancelled)}."
                continue

            skipped_deps = [d for d in deps if step_statuses.get(d) == StepStatus.SKIPPED.value]
            if skipped_deps:
                skips[sid] = f"Upstream dependency skipped: {', '.join(skipped_deps)}."
                continue

            if not all(step_statuses.get(d) == StepStatus.COMPLETED.value for d in deps):
                continue

            # Step-level inline condition check
            if step.condition is not None:
                cond_ok = ConditionEvaluator.evaluate(
                    condition=step.condition,
                    step_outputs=step_outputs,
                )
                if not cond_ok:
                    skips[sid] = f"Step condition '{step.condition.condition_id}' evaluated to false."
                    continue

            ready.append(step)

        return ReadinessEvaluation(ready_steps=ready, skip_reasons=skips)

    @staticmethod
    def resolve_step_inputs(
        *,
        step: DetailedWorkflowStep,
        plan: DetailedWorkflowPlan,
        step_outputs: dict[str, dict[str, Any]],
        execution_inputs: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Resolve static parameters + validated DataMappingRules from upstream step outputs."""
        resolved: dict[str, Any] = dict(step.parameters)

        # Apply explicit workflow execution input overrides safely if namespaced by step_id
        if execution_inputs and isinstance(execution_inputs.get(step.step_id), dict):
            resolved.update(execution_inputs[step.step_id])

        rules: list[DataMappingRule] = list(step.input_data_references) + [
            r for r in plan.data_mappings if r.target_step == step.step_id
        ]
        for rule in rules:
            src_out = step_outputs.get(rule.source_step)
            if src_out is None:
                if rule.required:
                    raise RuntimeMappingError(
                        f"Missing output from upstream step '{rule.source_step}' for mapping '{rule.target_parameter}'."
                    )
                continue
            if rule.source_field in src_out:
                resolved[rule.target_parameter] = src_out[rule.source_field]
            elif rule.required and rule.target_parameter not in resolved:
                raise RuntimeMappingError(
                    f"Required mapped field '{rule.source_field}' missing from '{rule.source_step}' output."
                )

        # Automatically propagate dataset_reference and runtime rows between linked local steps
        if "_runtime_rows" not in resolved and "rows" not in resolved and "records" not in resolved:
            for dep_id in step.depends_on:
                dep_out = step_outputs.get(dep_id) or {}
                if step.tool.value in {"data_validation", "report_generator"}:
                    if "dataset_reference" in dep_out and "dataset_reference" not in resolved:
                        resolved["dataset_reference"] = dep_out["dataset_reference"]
                    if "rows" in dep_out:
                        resolved["_runtime_rows"] = dep_out["rows"]
                    elif "valid_rows" in dep_out:
                        resolved["_runtime_rows"] = dep_out["valid_rows"]
                    if "duplicate_count" in dep_out:
                        resolved["_runtime_duplicate_count"] = dep_out["duplicate_count"]
                    if "invalid_count" in dep_out:
                        resolved["_runtime_invalid_count"] = dep_out["invalid_count"]
                    if "_runtime_rows" in resolved:
                        break

        return resolved
