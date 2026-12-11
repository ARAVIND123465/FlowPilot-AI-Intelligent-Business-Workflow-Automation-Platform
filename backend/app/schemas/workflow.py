from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.llm import LLMUsageSchema

ParameterValue = str | int | float | bool | None
RichParameterValue = str | int | float | bool | list[Any] | dict[str, Any] | None


class PlanningStatus(str, Enum):
    """Planning lifecycle status (distinct from runtime execution status)."""

    PLANNED = "planned"
    CLARIFICATION_REQUIRED = "clarification_required"
    UNSUPPORTED = "unsupported"


class PlannedTool(str, Enum):
    """Authoritative FlowPilot AI tool identifiers registered in ToolRegistry."""

    GOOGLE_SHEETS = "google_sheets"
    GMAIL = "gmail"
    SLACK = "slack"
    GOOGLE_DRIVE = "google_drive"
    CSV_PROCESSOR = "csv_processor"
    EXCEL_PROCESSOR = "excel_processor"
    DATA_VALIDATION = "data_validation"
    REPORT_GENERATOR = "report_generator"


class PlannedAction(str, Enum):
    """Authoritative FlowPilot AI tool action identifiers registered in ToolRegistry."""

    READ_ROWS = "read_rows"
    GET_COLUMNS = "get_columns"
    APPEND_ROWS = "append_rows"
    UPDATE_ROWS = "update_rows"
    SEND_CONFIRMATION = "send_confirmation"
    SEND_EMAIL = "send_email"
    DRAFT_EMAIL = "draft_email"
    SEND_MESSAGE = "send_message"
    NOTIFY_CHANNEL = "notify_channel"
    SEND_NOTIFICATION = "send_notification"
    POST_ALERT = "post_alert"
    READ_FILE = "read_file"
    UPLOAD_FILE = "upload_file"
    LIST_FILES = "list_files"
    CREATE_FOLDER = "create_folder"
    READ_CSV = "read_csv"
    VALIDATE_COLUMNS = "validate_columns"
    EXTRACT_ROWS = "extract_rows"
    PARSE_CSV = "parse_csv"
    EXPORT_CSV = "export_csv"
    READ_EXCEL = "read_excel"
    LIST_SHEETS = "list_sheets"
    PARSE_EXCEL = "parse_excel"
    EXPORT_EXCEL = "export_excel"
    VALIDATE_RECORDS = "validate_records"
    VALIDATE_ORDERS = "validate_orders"
    DETECT_DUPLICATES = "detect_duplicates"
    FILTER_DUPLICATES = "filter_duplicates"
    IDENTIFY_MISSING_VALUES = "identify_missing_values"
    VALIDATE_EMAIL_FORMAT = "validate_email_format"
    VALIDATE_SCHEMA = "validate_schema"
    SUMMARIZE_RECORDS = "summarize_records"
    GENERATE_SUMMARY = "generate_summary"
    GENERATE_VALIDATION_REPORT = "generate_validation_report"
    GENERATE_DUPLICATE_REPORT = "generate_duplicate_report"


class PlannedIntegration(str, Enum):
    """Planned external integrations (not yet live-connected)."""

    GOOGLE_SHEETS = "google_sheets"
    GMAIL = "gmail"
    SLACK = "slack"
    GOOGLE_DRIVE = "google_drive"


class MissingInformation(BaseModel):
    """Explicitly represents a required detail missing from the user instruction."""

    model_config = ConfigDict(extra="forbid")

    field_name: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=300)
    step_id: int | None = Field(default=None, ge=1)


class ApprovalRequirement(BaseModel):
    """Human-in-the-loop approval requirement for sensitive workflow actions."""

    model_config = ConfigDict(extra="forbid")

    required: bool
    reason: str | None = Field(default=None, max_length=300)
    actions_requiring_approval: list[str] = Field(default_factory=list)


class WorkflowStep(BaseModel):
    """Single ordered step in a suggested FlowPilot AI workflow plan."""

    model_config = ConfigDict(extra="forbid")

    step_id: int = Field(ge=1)
    tool: PlannedTool
    action: PlannedAction
    description: str = Field(min_length=1, max_length=300)
    parameters: dict[str, ParameterValue] = Field(default_factory=dict)
    depends_on: list[int] = Field(default_factory=list)


class WorkflowPlan(BaseModel):
    """Validated structured workflow plan generated from a business instruction."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0", min_length=1, max_length=20)
    workflow_name: str = Field(min_length=2, max_length=120)
    workflow_description: str = Field(min_length=5, max_length=600)
    intent: str = Field(min_length=2, max_length=100)
    planning_status: PlanningStatus
    steps: list[WorkflowStep] = Field(default_factory=list)
    required_integrations: list[PlannedIntegration] = Field(default_factory=list)
    missing_information: list[MissingInformation] = Field(default_factory=list)
    approval_requirement: ApprovalRequirement
    notes: str | None = Field(default=None, max_length=500)


# --- Task 9: Intelligent Workflow Planning Engine Schemas ---


class TriggerType(str, Enum):
    """Supported workflow trigger planning metadata types."""

    MANUAL = "manual"
    FILE_UPLOAD = "file_upload"
    SCHEDULED = "scheduled"
    WEBHOOK = "webhook"


class TriggerDefinition(BaseModel):
    """Planning metadata describing how a workflow would start."""

    model_config = ConfigDict(extra="forbid")

    type: TriggerType = TriggerType.MANUAL
    description: str = Field(
        default="Manual workflow planning request.",
        min_length=3,
        max_length=250,
    )
    execution_supported: bool = False
    implementation_status: Literal["planned", "planning_only"] = "planning_only"


class ConditionOperator(str, Enum):
    """Restricted, safe declarative business condition operators (never eval/exec)."""

    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    GREATER_THAN = "greater_than"
    LESS_THAN = "less_than"
    CONTAINS = "contains"
    EXISTS = "exists"
    IS_EMPTY = "is_empty"


class WorkflowCondition(BaseModel):
    """Declarative conditional branching rule attached to workflow steps."""

    model_config = ConfigDict(extra="forbid")

    condition_id: str = Field(min_length=1, max_length=64)
    source_step: str = Field(min_length=1, max_length=64)
    field_reference: str = Field(min_length=1, max_length=120)
    operator: ConditionOperator
    operand: ParameterValue = None
    description: str = Field(default="", max_length=300)
    true_branch_steps: list[str] = Field(default_factory=list)
    false_branch_steps: list[str] = Field(default_factory=list)


class DataMappingRule(BaseModel):
    """Validated data mapping linking a producer step output field to a consumer parameter."""

    model_config = ConfigDict(extra="forbid")

    source_step: str = Field(min_length=1, max_length=64)
    source_field: str = Field(min_length=1, max_length=80)
    target_step: str = Field(min_length=1, max_length=64)
    target_parameter: str = Field(min_length=1, max_length=80)
    data_type: str = Field(default="string", min_length=1, max_length=40)
    required: bool = True


class ParallelExecutionGroup(BaseModel):
    """Group of workflow steps analyzed for concurrency safety."""

    model_config = ConfigDict(extra="forbid")

    group_id: str = Field(min_length=1, max_length=64)
    step_ids: list[str] = Field(min_length=1)
    safe_for_concurrent_execution: bool
    rationale: str = Field(min_length=3, max_length=300)


class StepApprovalPolicy(BaseModel):
    """Backend-enforced approval policy attached to an individual planned step."""

    model_config = ConfigDict(extra="forbid")

    required: bool
    granted: Literal[False] = False
    risk_level: str = "low"
    reason: str | None = Field(default=None, max_length=300)


class RetryPolicy(BaseModel):
    """Retry metadata derived from ToolRegistry action idempotency & retry flags."""

    model_config = ConfigDict(extra="forbid")

    supports_retry: bool = False
    max_attempts: int = Field(default=1, ge=1, le=5)
    backoff_seconds: int = Field(default=0, ge=0, le=300)


class TimeoutPolicy(BaseModel):
    """Timeout configuration metadata for a planned step."""

    model_config = ConfigDict(extra="forbid")

    timeout_seconds: int = Field(default=30, ge=1, le=600)


class DecomposedTask(BaseModel):
    """Single decomposed task proposed by LLM TaskDecomposer before DAG resolution."""

    model_config = ConfigDict(extra="forbid")

    step_id: str = Field(min_length=1, max_length=64)
    step_name: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=3, max_length=300)
    tool: PlannedTool
    action: PlannedAction
    parameters: dict[str, RichParameterValue] = Field(default_factory=dict)
    explicit_depends_on: list[str] = Field(default_factory=list)
    condition: WorkflowCondition | None = None


class TaskDecompositionPayload(BaseModel):
    """Structured LLM decomposition output parsed before deterministic DAG & policy validation."""

    model_config = ConfigDict(extra="forbid")

    workflow_name: str = Field(min_length=2, max_length=120)
    workflow_description: str = Field(min_length=5, max_length=600)
    business_objective: str = Field(min_length=3, max_length=400)
    trigger_type: TriggerType = TriggerType.MANUAL
    planning_status: PlanningStatus = PlanningStatus.PLANNED
    tasks: list[DecomposedTask] = Field(default_factory=list)
    missing_information: list[MissingInformation] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=500)


class DetailedWorkflowStep(BaseModel):
    """Enterprise workflow step enriched with ToolRegistry schemas, policies, and mappings."""

    model_config = ConfigDict(extra="forbid")

    step_id: str = Field(min_length=1, max_length=64)
    step_name: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=3, max_length=300)
    tool: PlannedTool
    action: PlannedAction
    parameters: dict[str, RichParameterValue] = Field(default_factory=dict)
    expected_output_schema: dict[str, str] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    input_data_references: list[DataMappingRule] = Field(default_factory=list)
    condition: WorkflowCondition | None = None
    risk_level: str = "low"
    approval_requirement: StepApprovalPolicy
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    timeout_policy: TimeoutPolicy = Field(default_factory=TimeoutPolicy)
    implementation_status: str = "planned"


class WorkflowValidationIssue(BaseModel):
    """Single validation error or warning produced by WorkflowValidatorEngine."""

    model_config = ConfigDict(extra="forbid")

    code: str
    severity: Literal["error", "warning"] = "error"
    step_id: str | None = None
    field: str | None = None
    message: str


class WorkflowValidationReport(BaseModel):
    """Complete draft vs executable validation report for a workflow plan."""

    model_config = ConfigDict(extra="forbid")

    is_valid_draft: bool
    is_executable: bool
    errors: list[WorkflowValidationIssue] = Field(default_factory=list)
    warnings: list[WorkflowValidationIssue] = Field(default_factory=list)


class DetailedWorkflowPlan(BaseModel):
    """Validated, DAG-ordered enterprise workflow plan generated by Task 9 engine."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: str = Field(min_length=5, max_length=64)
    workflow_name: str = Field(min_length=2, max_length=120)
    workflow_description: str = Field(min_length=5, max_length=600)
    business_objective: str = Field(min_length=3, max_length=400)
    schema_version: str = "2.0"
    planning_status: PlanningStatus
    trigger: TriggerDefinition
    steps: list[DetailedWorkflowStep] = Field(default_factory=list)
    dependencies: dict[str, list[str]] = Field(default_factory=dict)
    execution_order: list[str] = Field(default_factory=list)
    parallel_groups: list[ParallelExecutionGroup] = Field(default_factory=list)
    conditional_branches: list[WorkflowCondition] = Field(default_factory=list)
    data_mappings: list[DataMappingRule] = Field(default_factory=list)
    required_integrations: list[PlannedIntegration] = Field(default_factory=list)
    missing_information: list[MissingInformation] = Field(default_factory=list)
    approval_requirements: ApprovalRequirement
    validation_results: WorkflowValidationReport
    is_executable: bool = False
    external_execution: Literal[False] = False


class WorkflowPlanDraftInput(BaseModel):
    """Request-supplied workflow draft used by /validate and /visualize (no shared DB storage)."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: str | None = Field(default=None, max_length=64)
    workflow_name: str = Field(min_length=2, max_length=120)
    workflow_description: str = Field(default="Business workflow draft.", min_length=5, max_length=600)
    business_objective: str = Field(default="Validate workflow draft.", min_length=3, max_length=400)
    trigger: TriggerDefinition = Field(default_factory=TriggerDefinition)
    steps: list[DecomposedTask] = Field(default_factory=list)
    data_mappings: list[DataMappingRule] = Field(default_factory=list)
    conditional_branches: list[WorkflowCondition] = Field(default_factory=list)
    missing_information: list[MissingInformation] = Field(default_factory=list)


class WorkflowVisualizationNode(BaseModel):
    """React Flow-compatible graph node metadata (with escaped safe labels)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    type: Literal["tool_step", "approval_gate", "trigger"] = "tool_step"
    position: dict[str, int]
    data: dict[str, Any]


class WorkflowVisualizationEdge(BaseModel):
    """React Flow-compatible directed edge metadata."""

    model_config = ConfigDict(extra="forbid")

    id: str
    source: str
    target: str
    label: str | None = None
    conditional: bool = False


class WorkflowVisualizationResult(BaseModel):
    """Safe Mermaid + React Flow visualization data for a workflow plan."""

    model_config = ConfigDict(extra="forbid")

    mermaid: str
    nodes: list[WorkflowVisualizationNode]
    edges: list[WorkflowVisualizationEdge]
    execution_groups: list[ParallelExecutionGroup] = Field(default_factory=list)
    approval_nodes: list[str] = Field(default_factory=list)


class WorkflowPlanRequest(BaseModel):
    """Request body for POST /api/v1/ai/workflows/plan."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(..., min_length=1, max_length=4000)
    include_visualization: bool = True

    @field_validator("instruction")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned


class WorkflowValidateRequest(BaseModel):
    """Request body for POST /api/v1/ai/workflows/validate."""

    model_config = ConfigDict(extra="forbid")

    draft: WorkflowPlanDraftInput


class WorkflowVisualizeRequest(BaseModel):
    """Request body for POST /api/v1/ai/workflows/visualize."""

    model_config = ConfigDict(extra="forbid")

    draft: WorkflowPlanDraftInput


class WorkflowPlanResponse(BaseModel):
    """Response body for POST /api/v1/ai/workflows/plan."""

    status: str = "success"
    framework: str = "langgraph"
    provider: str = "gemini"
    model: str
    prompt_version: str = "workflow_decomposition_v1"
    workflow: DetailedWorkflowPlan
    visualization: WorkflowVisualizationResult | None = None
    usage: LLMUsageSchema | None = None
    latency_ms: float = 0.0


class WorkflowValidateResponse(BaseModel):
    """Response body for POST /api/v1/ai/workflows/validate."""

    status: str = "success"
    workflow: DetailedWorkflowPlan
    validation_results: WorkflowValidationReport


class WorkflowVisualizeResponse(BaseModel):
    """Response body for POST /api/v1/ai/workflows/visualize."""

    status: str = "success"
    workflow_id: str
    visualization: WorkflowVisualizationResult
