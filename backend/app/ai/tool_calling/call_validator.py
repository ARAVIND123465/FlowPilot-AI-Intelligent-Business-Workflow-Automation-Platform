from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.ai.tools.validator import ToolValidator
from app.schemas.tool_calling import (
    ProposedFunctionCall,
    ToolCallStatus,
    ToolCallValidationResult,
)

_SCHEMA_FAILURE_CODES: frozenset[str] = frozenset(
    {
        "UNEXPECTED_PARAMETER",
        "INVALID_PARAMETER_TYPE",
        "INVALID_PARAMETER_LENGTH",
        "INVALID_PARAMETER_VALUE",
        "INVALID_EMAIL_FORMAT",
        "INVALID_FILE_REFERENCE",
    }
)


class ToolCallValidator:
    """Validates LLM-proposed function calls against ToolRegistry and backend safety rules."""

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        tool_validator: ToolValidator | None = None,
        declaration_builder: FunctionDeclarationBuilder | None = None,
    ) -> None:
        self._registry = registry or get_tool_registry()
        self._validator = tool_validator or ToolValidator(registry=self._registry)
        self._builder = declaration_builder or FunctionDeclarationBuilder(
            registry=self._registry,
            include_aliases=True,
        )

    def validate_call(self, call: ProposedFunctionCall) -> ToolCallValidationResult:
        """Deterministically classify a proposed function call into a controlled status."""
        resolved = (
            (call.tool_id, call.action_id)
            if call.tool_id and call.action_id
            else self._builder.resolve(call.function_name)
        )

        if resolved is None:
            return ToolCallValidationResult(
                call_id=call.call_id,
                function_name=call.function_name,
                status=ToolCallStatus.UNSUPPORTED,
                is_valid=False,
                can_simulate=False,
                issues=[
                    f"Function '{call.function_name}' is not registered in FlowPilot ToolRegistry."
                ],
            )

        tool_id, action_id = resolved
        val_result = self._validator.validate(
            tool_id=tool_id,
            action_id=action_id,
            parameters=call.arguments,
            mode="executable",
        )

        issue_codes = {issue.code for issue in val_result.issues}
        non_planned_issues = [
            issue for issue in val_result.issues if issue.code != "PLANNED_TOOL_NOT_EXECUTABLE"
        ]
        risk_level = val_result.policy.risk_level.value if val_result.policy else None
        requires_approval = val_result.policy.requires_approval if val_result.policy else False
        impl_status = (
            val_result.implementation_status.value
            if val_result.implementation_status
            else None
        )

        # 1. Unsupported / disabled checks
        if issue_codes & {"UNKNOWN_TOOL", "UNKNOWN_ACTION", "UNSUPPORTED_OPERATION", "TOOL_DISABLED"}:
            return ToolCallValidationResult(
                call_id=call.call_id,
                function_name=call.function_name,
                tool_id=tool_id,
                action_id=action_id,
                status=ToolCallStatus.UNSUPPORTED,
                is_valid=False,
                can_simulate=False,
                missing_arguments=val_result.missing_parameters,
                issues=[i.message for i in non_planned_issues],
                risk_level=risk_level,
                requires_approval=requires_approval,
                implementation_status=impl_status,
            )

        # 2. Schema / type / unsafe argument checks
        if issue_codes & _SCHEMA_FAILURE_CODES:
            return ToolCallValidationResult(
                call_id=call.call_id,
                function_name=call.function_name,
                tool_id=tool_id,
                action_id=action_id,
                status=ToolCallStatus.FAILED,
                is_valid=False,
                can_simulate=False,
                missing_arguments=val_result.missing_parameters,
                issues=[i.message for i in non_planned_issues],
                risk_level=risk_level,
                requires_approval=requires_approval,
                implementation_status=impl_status,
            )

        # 3. Incomplete arguments (missing required fields)
        if val_result.missing_parameters:
            return ToolCallValidationResult(
                call_id=call.call_id,
                function_name=call.function_name,
                tool_id=tool_id,
                action_id=action_id,
                status=ToolCallStatus.CLARIFICATION_REQUIRED,
                is_valid=False,
                can_simulate=False,
                missing_arguments=val_result.missing_parameters,
                issues=[i.message for i in non_planned_issues],
                risk_level=risk_level,
                requires_approval=requires_approval,
                implementation_status=impl_status,
            )

        # 4. Sensitive actions requiring human approval -> simulate approval-required state and stop
        if requires_approval:
            return ToolCallValidationResult(
                call_id=call.call_id,
                function_name=call.function_name,
                tool_id=tool_id,
                action_id=action_id,
                status=ToolCallStatus.APPROVAL_REQUIRED,
                is_valid=True,
                can_simulate=True,
                missing_arguments=[],
                issues=[
                    val_result.policy.policy_reason
                    if val_result.policy
                    else "Human approval is required for this action."
                ],
                risk_level=risk_level,
                requires_approval=True,
                implementation_status=impl_status,
            )

        # 5. Valid low-risk proposed call eligible for deterministic simulation
        return ToolCallValidationResult(
            call_id=call.call_id,
            function_name=call.function_name,
            tool_id=tool_id,
            action_id=action_id,
            status=ToolCallStatus.VALIDATED,
            is_valid=True,
            can_simulate=True,
            missing_arguments=[],
            issues=[],
            risk_level=risk_level,
            requires_approval=False,
            implementation_status=impl_status,
        )
