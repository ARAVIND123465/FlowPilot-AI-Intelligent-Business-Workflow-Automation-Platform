from typing import Any

from app.schemas.workflow import ConditionOperator, WorkflowCondition


class ConditionEvaluationError(Exception):
    """Raised when a declarative business condition has invalid field or type references."""


class ConditionEvaluator:
    """Restricted declarative condition evaluator (never uses eval, exec, or arbitrary code)."""

    @staticmethod
    def _resolve_field(source_output: dict[str, Any], field_path: str) -> tuple[bool, Any]:
        parts = [p.strip() for p in (field_path or "").split(".") if p.strip()]
        if not parts:
            raise ConditionEvaluationError("Condition field_reference cannot be empty.")

        cur: Any = source_output
        for part in parts:
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return False, None
        return True, cur

    @classmethod
    def evaluate(
        cls,
        *,
        condition: WorkflowCondition,
        step_outputs: dict[str, dict[str, Any]],
    ) -> bool:
        """Evaluate one WorkflowCondition deterministically against completed upstream outputs."""
        src_out = step_outputs.get(condition.source_step)
        if src_out is None:
            raise ConditionEvaluationError(
                f"Source step '{condition.source_step}' output is unavailable for condition '{condition.condition_id}'."
            )

        found, actual = cls._resolve_field(src_out, condition.field_reference)
        op = condition.operator
        operand = condition.operand

        if op == ConditionOperator.EXISTS:
            return found and actual is not None
        if op == ConditionOperator.IS_EMPTY:
            if not found or actual is None:
                return True
            if isinstance(actual, (str, list, dict, set, tuple)):
                return len(actual) == 0
            return False
        if not found:
            return False

        if op == ConditionOperator.EQUALS:
            return actual == operand
        if op == ConditionOperator.NOT_EQUALS:
            return actual != operand

        if op in {ConditionOperator.GREATER_THAN, ConditionOperator.LESS_THAN}:
            if isinstance(actual, bool) or isinstance(operand, bool):
                raise ConditionEvaluationError("Numeric comparison requires numeric operands, not booleans.")
            try:
                left = float(actual)
                right = float(operand)  # type: ignore[arg-type]
            except (TypeError, ValueError) as exc:
                raise ConditionEvaluationError(
                    f"Operator '{op.value}' requires numeric values (got {type(actual).__name__} and {type(operand).__name__})."
                ) from exc
            return left > right if op == ConditionOperator.GREATER_THAN else left < right

        if op == ConditionOperator.CONTAINS:
            if operand is None:
                return False
            if isinstance(actual, str):
                return str(operand) in actual
            if isinstance(actual, (list, tuple, set, dict)):
                return operand in actual
            raise ConditionEvaluationError(
                f"Operator 'contains' requires string or collection (got {type(actual).__name__})."
            )

        raise ConditionEvaluationError(f"Unsupported condition operator: {op}")
