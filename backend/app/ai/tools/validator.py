import re
from typing import Any, Literal

from app.ai.tools.base import (
    ParameterFieldDefinition,
    ParameterFormat,
    ParameterType,
    ToolImplementationStatus,
)
from app.ai.tools.policies import is_unsupported_operation_name
from app.ai.tools.registry import (
    ToolActionNotFoundError,
    ToolNotFoundError,
    ToolRegistry,
    get_tool_registry,
)
from app.schemas.tools import ToolValidationIssue, ToolValidationResponse

_EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_SAFE_FILE_REF_REGEX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,126}[A-Za-z0-9]$")


def _matches_param_type(value: Any, expected: ParameterType) -> bool:
    if expected == ParameterType.STRING:
        return isinstance(value, str)
    if expected == ParameterType.INTEGER:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == ParameterType.NUMBER:
        return (isinstance(value, (int, float)) and not isinstance(value, bool))
    if expected == ParameterType.BOOLEAN:
        return isinstance(value, bool)
    if expected == ParameterType.ARRAY:
        return isinstance(value, list)
    if expected == ParameterType.OBJECT:
        return isinstance(value, dict)
    return False


def _is_safe_file_reference(value: str) -> bool:
    """Allow safe internal identifiers only; forbid directory traversal and OS paths."""
    if not value or "/" in value or "\\" in value or ".." in value or ":" in value:
        return False
    if any(ch.isspace() for ch in value):
        return False
    return bool(_SAFE_FILE_REF_REGEX.match(value))


class ToolValidator:
    """Deterministic parameter, safety, and policy validator for registered tools."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self._registry = registry or get_tool_registry()

    def validate(
        self,
        *,
        tool_id: str,
        action_id: str,
        parameters: dict[str, Any] | None = None,
        mode: Literal["executable", "suggestion"] = "executable",
    ) -> ToolValidationResponse:
        """Validate a proposed tool action without executing it."""
        cleaned_tool = tool_id.strip()
        cleaned_action = action_id.strip()
        params = dict(parameters or {})
        issues: list[ToolValidationIssue] = []

        # 1. Explicit block for destructive/arbitrary operations
        if is_unsupported_operation_name(cleaned_tool) or is_unsupported_operation_name(cleaned_action):
            issues.append(
                ToolValidationIssue(
                    code="UNSUPPORTED_OPERATION",
                    message=f"Operation '{cleaned_tool}.{cleaned_action}' is unsupported for safety reasons.",
                )
            )
            return ToolValidationResponse(
                tool_id=cleaned_tool,
                action_id=cleaned_action,
                mode=mode,
                is_valid_schema=False,
                is_executable=False,
                can_execute_now=False,
                issues=issues,
            )

        # 2. Registry lookup (unknown tool / unknown action)
        try:
            tool = self._registry.get_tool(cleaned_tool)
        except ToolNotFoundError as exc:
            issues.append(ToolValidationIssue(code="UNKNOWN_TOOL", message=str(exc)))
            return ToolValidationResponse(
                tool_id=cleaned_tool,
                action_id=cleaned_action,
                mode=mode,
                is_valid_schema=False,
                is_executable=False,
                can_execute_now=False,
                issues=issues,
            )

        try:
            action = self._registry.get_action(tool.tool_id, cleaned_action)
        except ToolActionNotFoundError as exc:
            issues.append(ToolValidationIssue(code="UNKNOWN_ACTION", message=str(exc)))
            return ToolValidationResponse(
                tool_id=tool.tool_id,
                action_id=cleaned_action,
                mode=mode,
                is_valid_schema=False,
                is_executable=False,
                can_execute_now=False,
                implementation_status=tool.implementation_status,
                issues=issues,
            )

        policy = self._registry.get_approval_policy(tool.tool_id, action.action_id)
        permissions = self._registry.get_required_permissions(tool.tool_id, action.action_id)

        field_map: dict[str, ParameterFieldDefinition] = {
            f.name: f for f in action.input_schema.fields
        }

        # 3. Unexpected parameter check
        for key in params:
            if key not in field_map:
                issues.append(
                    ToolValidationIssue(
                        code="UNEXPECTED_PARAMETER",
                        field=key,
                        message=f"Parameter '{key}' is not defined for '{tool.tool_id}.{action.action_id}'.",
                    )
                )

        # 4. Missing required parameters (distinguish suggestion vs executable mode)
        missing_params: list[str] = []
        for req_name in action.required_parameters:
            val = params.get(req_name)
            is_missing = req_name not in params or val is None or (isinstance(val, str) and not val.strip())
            if is_missing:
                missing_params.append(req_name)
                if mode == "executable":
                    issues.append(
                        ToolValidationIssue(
                            code="MISSING_REQUIRED_PARAMETER",
                            field=req_name,
                            message=f"Required parameter '{req_name}' is missing.",
                        )
                    )

        # 5. Parameter type & semantic format validation for supplied values
        for key, value in params.items():
            field_def = field_map.get(key)
            if field_def is None or value is None:
                continue

            if not _matches_param_type(value, field_def.param_type):
                issues.append(
                    ToolValidationIssue(
                        code="INVALID_PARAMETER_TYPE",
                        field=key,
                        message=(
                            f"Parameter '{key}' must be of type '{field_def.param_type.value}'."
                        ),
                    )
                )
                continue

            if isinstance(value, str):
                trimmed = value.strip()
                if field_def.min_length is not None and len(trimmed) < field_def.min_length:
                    issues.append(
                        ToolValidationIssue(
                            code="INVALID_PARAMETER_LENGTH",
                            field=key,
                            message=f"Parameter '{key}' must be at least {field_def.min_length} characters.",
                        )
                    )
                if field_def.max_length is not None and len(trimmed) > field_def.max_length:
                    issues.append(
                        ToolValidationIssue(
                            code="INVALID_PARAMETER_LENGTH",
                            field=key,
                            message=f"Parameter '{key}' exceeds max length {field_def.max_length}.",
                        )
                    )
                if field_def.allowed_values and trimmed not in field_def.allowed_values:
                    issues.append(
                        ToolValidationIssue(
                            code="INVALID_PARAMETER_VALUE",
                            field=key,
                            message=f"Parameter '{key}' must be one of {field_def.allowed_values}.",
                        )
                    )

                if field_def.value_format == ParameterFormat.EMAIL and not _EMAIL_REGEX.match(trimmed):
                    issues.append(
                        ToolValidationIssue(
                            code="INVALID_EMAIL_FORMAT",
                            field=key,
                            message=f"Parameter '{key}' is not a valid email address.",
                        )
                    )
                elif field_def.value_format == ParameterFormat.FILE_REFERENCE and not _is_safe_file_reference(trimmed):
                    issues.append(
                        ToolValidationIssue(
                            code="INVALID_FILE_REFERENCE",
                            field=key,
                            message=(
                                f"Parameter '{key}' must be a safe internal file/dataset reference "
                                "(arbitrary filesystem paths and traversal characters are forbidden)."
                            ),
                        )
                    )

            if key == "attachments" and isinstance(value, list):
                for item in value:
                    if not isinstance(item, str) or not _is_safe_file_reference(item.strip()):
                        issues.append(
                            ToolValidationIssue(
                                code="INVALID_FILE_REFERENCE",
                                field="attachments",
                                message="Attachment entries must be safe internal file references.",
                            )
                        )
                        break

        # 6. Planned / Disabled implementation check
        can_execute_now = False
        if tool.implementation_status == ToolImplementationStatus.DISABLED:
            issues.append(
                ToolValidationIssue(
                    code="TOOL_DISABLED",
                    message=f"Tool '{tool.tool_id}' is currently disabled.",
                )
            )
        elif tool.implementation_status == ToolImplementationStatus.PLANNED and mode == "executable":
            issues.append(
                ToolValidationIssue(
                    code="PLANNED_TOOL_NOT_EXECUTABLE",
                    message=(
                        f"Tool '{tool.tool_id}' has implementation_status='planned' and cannot be executed yet."
                    ),
                )
            )

        schema_error_codes = {
            "UNEXPECTED_PARAMETER",
            "INVALID_PARAMETER_TYPE",
            "INVALID_PARAMETER_LENGTH",
            "INVALID_PARAMETER_VALUE",
            "INVALID_EMAIL_FORMAT",
            "INVALID_FILE_REFERENCE",
        }
        has_schema_errors = any(issue.code in schema_error_codes for issue in issues)
        is_valid_schema = not has_schema_errors and (
            mode == "suggestion" or len(missing_params) == 0
        )
        is_executable = (
            mode == "executable"
            and len(issues) == 0
            and tool.implementation_status == ToolImplementationStatus.IMPLEMENTED
        )

        return ToolValidationResponse(
            tool_id=tool.tool_id,
            action_id=action.action_id,
            mode=mode,
            is_valid_schema=is_valid_schema,
            is_executable=is_executable,
            can_execute_now=can_execute_now,
            implementation_status=tool.implementation_status,
            missing_parameters=missing_params,
            issues=issues,
            policy=policy,
            required_permissions=permissions,
        )
