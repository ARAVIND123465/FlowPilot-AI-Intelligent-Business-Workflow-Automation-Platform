from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class ToolCategory(str, Enum):
    """Controlled business capability categories in the FlowPilot AI Tool Registry."""

    DATA_SOURCE = "data_source"
    COMMUNICATION = "communication"
    DOCUMENT_MANAGEMENT = "document_management"
    FILE_PROCESSING = "file_processing"
    DATA_PROCESSING = "data_processing"
    REPORTING = "reporting"


class ToolImplementationStatus(str, Enum):
    """Tool lifecycle implementation status (distinct from per-workspace OAuth connection)."""

    PLANNED = "planned"
    IMPLEMENTED = "implemented"
    DISABLED = "disabled"


class ToolRiskLevel(str, Enum):
    """Backend-enforced risk classification for tool actions."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ParameterType(str, Enum):
    """JSON-compatible parameter data types for action schemas."""

    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"


class ParameterFormat(str, Enum):
    """Semantic validation formats enforced deterministically by ToolValidator."""

    PLAIN = "plain"
    EMAIL = "email"
    FILE_REFERENCE = "file_reference"
    SPREADSHEET_ID = "spreadsheet_id"
    CHANNEL_ID = "channel_id"
    FOLDER_ID = "folder_id"
    FILE_ID = "file_id"


class ParameterFieldDefinition(BaseModel):
    """Typed parameter field specification for a tool action."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64)
    param_type: ParameterType
    description: str = Field(min_length=3, max_length=300)
    required: bool = False
    value_format: ParameterFormat = ParameterFormat.PLAIN
    min_length: int | None = Field(default=None, ge=0)
    max_length: int | None = Field(default=None, ge=1)
    allowed_values: list[str] = Field(default_factory=list)
    default: str | int | float | bool | None = None


class ActionSchemaSpec(BaseModel):
    """Structured parameter or output schema specification."""

    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=3, max_length=300)
    fields: list[ParameterFieldDefinition] = Field(default_factory=list)


class ApprovalPolicySummary(BaseModel):
    """Effective risk and approval policy determined by backend rules."""

    model_config = ConfigDict(extra="forbid")

    tool_id: str
    action_id: str
    risk_level: ToolRiskLevel
    requires_approval: bool
    modifies_external_data: bool
    is_unsupported: bool = False
    policy_reason: str = Field(min_length=3, max_length=300)
    note: str = Field(
        default="Human approval requirement does not grant user/workspace authorization.",
        max_length=200,
    )


class ToolActionDefinition(BaseModel):
    """Metadata and safety specification for a single registered tool action."""

    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=5, max_length=400)
    input_schema: ActionSchemaSpec
    output_schema: ActionSchemaSpec
    required_parameters: list[str] = Field(default_factory=list)
    optional_parameters: list[str] = Field(default_factory=list)
    required_permissions: list[str] = Field(default_factory=list)
    risk_level: ToolRiskLevel
    requires_approval: bool
    modifies_external_data: bool
    supports_retry: bool
    is_idempotent: bool
    backward_compatible_alias: bool = False


class ToolDefinition(BaseModel):
    """Metadata definition for an authoritative FlowPilot AI registered tool."""

    model_config = ConfigDict(extra="forbid")

    tool_id: str = Field(min_length=1, max_length=64)
    tool_name: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=5, max_length=500)
    category: ToolCategory
    supported_actions: list[ToolActionDefinition] = Field(min_length=1)
    required_integration: str | None = Field(default=None, max_length=64)
    implementation_status: ToolImplementationStatus = ToolImplementationStatus.PLANNED
    version: str = Field(default="1.0.0", min_length=1, max_length=20)
    connected_by_default: bool = Field(
        default=False,
        description="Integration connection is tracked separately per workspace and never assumed active.",
    )

    def get_action(self, action_id: str) -> ToolActionDefinition | None:
        """Look up an action by identifier within this tool."""
        for action in self.supported_actions:
            if action.action_id == action_id:
                return action
        return None
