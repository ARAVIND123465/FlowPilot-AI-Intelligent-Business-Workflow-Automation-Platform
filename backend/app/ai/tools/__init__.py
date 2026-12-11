from typing import TYPE_CHECKING

from app.ai.tools.base import (
    ActionSchemaSpec,
    ApprovalPolicySummary,
    ParameterFieldDefinition,
    ParameterFormat,
    ParameterType,
    ToolActionDefinition,
    ToolCategory,
    ToolDefinition,
    ToolImplementationStatus,
    ToolRiskLevel,
)
from app.ai.tools.policies import evaluate_approval_policy, is_unsupported_operation_name
from app.ai.tools.registry import (
    ToolActionNotFoundError,
    ToolNotFoundError,
    ToolRegistry,
    ToolRegistryError,
    get_tool_registry,
)

if TYPE_CHECKING:
    from app.ai.tools.discovery import ToolDiscovery
    from app.ai.tools.validator import ToolValidator


def __getattr__(name: str):
    if name == "ToolDiscovery":
        from app.ai.tools.discovery import ToolDiscovery

        return ToolDiscovery
    if name == "ToolValidator":
        from app.ai.tools.validator import ToolValidator

        return ToolValidator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ActionSchemaSpec",
    "ApprovalPolicySummary",
    "ParameterFieldDefinition",
    "ParameterFormat",
    "ParameterType",
    "ToolActionDefinition",
    "ToolActionNotFoundError",
    "ToolCategory",
    "ToolDefinition",
    "ToolDiscovery",
    "ToolImplementationStatus",
    "ToolNotFoundError",
    "ToolRegistry",
    "ToolRegistryError",
    "ToolRiskLevel",
    "ToolValidator",
    "evaluate_approval_policy",
    "get_tool_registry",
    "is_unsupported_operation_name",
]
