import re

from app.schemas.workflow import (
    ConditionOperator,
    WorkflowCondition,
    WorkflowValidationIssue,
)

_SAFE_FIELD_REGEX = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,119}$")
_FORBIDDEN_TOKENS: tuple[str, ...] = ("__", "eval", "exec", "import", "lambda", ";", "(", ")")


class ConditionBuilder:
    """Validates restricted declarative workflow conditions (zero eval/exec)."""

    @staticmethod
    def validate_conditions(
        conditions: list[WorkflowCondition],
        *,
        step_ids: set[str],
        execution_order: list[str],
        max_conditions: int = 20,
    ) -> list[WorkflowValidationIssue]:
        issues: list[WorkflowValidationIssue] = []

        if len(conditions) > max_conditions:
            issues.append(
                WorkflowValidationIssue(
                    code="WORKFLOW_MAX_CONDITIONS_EXCEEDED",
                    severity="error",
                    message=f"Workflow defines {len(conditions)} conditions, exceeding max limit of {max_conditions}.",
                )
            )

        order_pos = {sid: idx for idx, sid in enumerate(execution_order)}
        seen_ids: set[str] = set()

        for cond in conditions:
            if cond.condition_id in seen_ids:
                issues.append(
                    WorkflowValidationIssue(
                        code="DUPLICATE_CONDITION_ID",
                        severity="error",
                        field=cond.condition_id,
                        message=f"Duplicate condition_id '{cond.condition_id}'.",
                    )
                )
            seen_ids.add(cond.condition_id)

            # Safe field reference check
            field_ref = cond.field_reference.strip()
            lowered_ref = field_ref.lower()
            if not _SAFE_FIELD_REGEX.match(field_ref) or any(tok in lowered_ref for tok in _FORBIDDEN_TOKENS):
                issues.append(
                    WorkflowValidationIssue(
                        code="UNSAFE_CONDITION_FIELD",
                        severity="error",
                        step_id=cond.source_step,
                        field="field_reference",
                        message=f"Condition '{cond.condition_id}' uses an invalid or unsafe field_reference '{field_ref}'.",
                    )
                )

            if cond.source_step not in step_ids:
                issues.append(
                    WorkflowValidationIssue(
                        code="INVALID_CONDITION_SOURCE",
                        severity="error",
                        step_id=cond.source_step,
                        message=f"Condition '{cond.condition_id}' references unknown source_step '{cond.source_step}'.",
                    )
                )

            # Operand compatibility check
            if cond.operator in (ConditionOperator.GREATER_THAN, ConditionOperator.LESS_THAN):
                if not isinstance(cond.operand, (int, float)) or isinstance(cond.operand, bool):
                    issues.append(
                        WorkflowValidationIssue(
                            code="INVALID_CONDITION_OPERAND",
                            severity="error",
                            step_id=cond.source_step,
                            field="operand",
                            message=f"Numeric operator '{cond.operator.value}' requires a numeric operand.",
                        )
                    )
            elif cond.operator in (ConditionOperator.EXISTS, ConditionOperator.IS_EMPTY):
                if cond.operand is not None:
                    issues.append(
                        WorkflowValidationIssue(
                            code="INVALID_CONDITION_OPERAND",
                            severity="error",
                            step_id=cond.source_step,
                            field="operand",
                            message=f"Unary operator '{cond.operator.value}' must not specify an operand.",
                        )
                    )

            # Branch step existence & DAG ordering check
            for branch_sid in (*cond.true_branch_steps, *cond.false_branch_steps):
                if branch_sid not in step_ids:
                    issues.append(
                        WorkflowValidationIssue(
                            code="INVALID_CONDITION_BRANCH",
                            severity="error",
                            step_id=branch_sid,
                            message=f"Condition '{cond.condition_id}' references unknown target step '{branch_sid}'.",
                        )
                    )
                elif cond.source_step in order_pos and branch_sid in order_pos:
                    if order_pos[cond.source_step] >= order_pos[branch_sid]:
                        issues.append(
                            WorkflowValidationIssue(
                                code="INVALID_CONDITION_ORDER",
                                severity="error",
                                step_id=branch_sid,
                                message=(
                                    f"Condition source '{cond.source_step}' must execute before branch target '{branch_sid}'."
                                ),
                            )
                        )

        return issues
