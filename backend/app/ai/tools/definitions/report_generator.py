from app.ai.tools.base import (
    ActionSchemaSpec,
    ParameterFieldDefinition,
    ParameterFormat,
    ParameterType,
    ToolActionDefinition,
    ToolCategory,
    ToolDefinition,
    ToolImplementationStatus,
    ToolRiskLevel,
)

_DATASET_REF_FIELD = ParameterFieldDefinition(
    name="dataset_reference",
    param_type=ParameterType.STRING,
    description="Internal FlowPilot dataset reference used to compile the report.",
    required=True,
    value_format=ParameterFormat.FILE_REFERENCE,
    min_length=3,
    max_length=128,
)

_REPORT_NAME_FIELD = ParameterFieldDefinition(
    name="report_name",
    param_type=ParameterType.STRING,
    description="Human-readable title/name for the generated business report.",
    required=True,
    min_length=2,
    max_length=120,
)

_REPORT_FORMAT_FIELD = ParameterFieldDefinition(
    name="report_format",
    param_type=ParameterType.STRING,
    description="Desired report output format ('json', 'csv', 'xlsx', or 'pdf').",
    required=False,
    allowed_values=["json", "csv", "xlsx", "pdf"],
    default="json",
)

_REPORT_OUTPUT_SCHEMA = ActionSchemaSpec(
    description="Structured report metadata schema (actual file generation is planned).",
    fields=[
        ParameterFieldDefinition(
            name="report_reference",
            param_type=ParameterType.STRING,
            description="Internal report artifact identifier.",
            required=True,
        ),
        ParameterFieldDefinition(
            name="report_name",
            param_type=ParameterType.STRING,
            description="Generated report title.",
            required=True,
        ),
        ParameterFieldDefinition(
            name="report_format",
            param_type=ParameterType.STRING,
            description="Output format of the report.",
            required=True,
        ),
        ParameterFieldDefinition(
            name="summary",
            param_type=ParameterType.OBJECT,
            description="Structured report metrics and section totals.",
            required=True,
        ),
        ParameterFieldDefinition(
            name="record_count",
            param_type=ParameterType.INTEGER,
            description="Number of source records summarized.",
            required=True,
        ),
    ],
)

REPORT_GENERATOR_TOOL = ToolDefinition(
    tool_id="report_generator",
    tool_name="Business Report Generator",
    description=(
        "Define structured business summaries, validation reports, and duplicate reports from validated "
        "datasets. Actual report file rendering is planned."
    ),
    category=ToolCategory.REPORTING,
    required_integration=None,
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        ToolActionDefinition(
            action_id="generate_summary",
            description="Compile an executive business summary report from a dataset reference.",
            input_schema=ActionSchemaSpec(
                description="Parameters to build a business summary report.",
                fields=[_DATASET_REF_FIELD, _REPORT_NAME_FIELD, _REPORT_FORMAT_FIELD],
            ),
            output_schema=_REPORT_OUTPUT_SCHEMA,
            required_parameters=["dataset_reference", "report_name"],
            optional_parameters=["report_format"],
            required_permissions=["reports:generate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="generate_validation_report",
            description="Compile a data quality and validation diagnostic report.",
            input_schema=ActionSchemaSpec(
                description="Parameters to build a validation report.",
                fields=[_DATASET_REF_FIELD, _REPORT_NAME_FIELD, _REPORT_FORMAT_FIELD],
            ),
            output_schema=_REPORT_OUTPUT_SCHEMA,
            required_parameters=["dataset_reference", "report_name"],
            optional_parameters=["report_format"],
            required_permissions=["reports:generate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="generate_duplicate_report",
            description="Compile a duplicate-detection findings report without modifying source records.",
            input_schema=ActionSchemaSpec(
                description="Parameters to build a duplicate-detection report.",
                fields=[_DATASET_REF_FIELD, _REPORT_NAME_FIELD, _REPORT_FORMAT_FIELD],
            ),
            output_schema=_REPORT_OUTPUT_SCHEMA,
            required_parameters=["dataset_reference", "report_name"],
            optional_parameters=["report_format"],
            required_permissions=["reports:generate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
    ],
)
