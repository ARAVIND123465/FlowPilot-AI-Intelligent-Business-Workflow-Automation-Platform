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

_FILE_REFERENCE_FIELD = ParameterFieldDefinition(
    name="file_reference",
    param_type=ParameterType.STRING,
    description="Internal FlowPilot uploaded CSV file identifier (e.g. 'file_dec_orders_csv'). Never an arbitrary OS path.",
    required=True,
    value_format=ParameterFormat.FILE_REFERENCE,
    min_length=3,
    max_length=128,
)

_DELIMITER_FIELD = ParameterFieldDefinition(
    name="delimiter",
    param_type=ParameterType.STRING,
    description="Optional single-character CSV delimiter (defaults to ',').",
    required=False,
    min_length=1,
    max_length=2,
    default=",",
)

_REQUIRED_COLUMNS_FIELD = ParameterFieldDefinition(
    name="required_columns",
    param_type=ParameterType.ARRAY,
    description="List of expected column headers to verify.",
    required=True,
)

CSV_PROCESSOR_TOOL = ToolDefinition(
    tool_id="csv_processor",
    tool_name="CSV Processor",
    description=(
        "Read, validate columns, and extract rows from uploaded CSV business files using "
        "internal file references. File execution engine is planned."
    ),
    category=ToolCategory.FILE_PROCESSING,
    required_integration=None,
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        ToolActionDefinition(
            action_id="read_csv",
            description="Read headers and row metadata from an uploaded CSV file reference.",
            input_schema=ActionSchemaSpec(
                description="Parameters to read a CSV file reference.",
                fields=[_FILE_REFERENCE_FIELD, _DELIMITER_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Parsed CSV dataset summary and rows.",
                fields=[
                    ParameterFieldDefinition(
                        name="columns",
                        param_type=ParameterType.ARRAY,
                        description="Detected CSV column names.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="row_count",
                        param_type=ParameterType.INTEGER,
                        description="Total CSV rows read.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="dataset_reference",
                        param_type=ParameterType.STRING,
                        description="Internal dataset reference for downstream validation or reporting.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["file_reference"],
            optional_parameters=["delimiter"],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="validate_columns",
            description="Verify that required columns exist in an uploaded CSV file.",
            input_schema=ActionSchemaSpec(
                description="Parameters to validate CSV column headers.",
                fields=[_FILE_REFERENCE_FIELD, _REQUIRED_COLUMNS_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="CSV header validation result.",
                fields=[
                    ParameterFieldDefinition(
                        name="is_valid",
                        param_type=ParameterType.BOOLEAN,
                        description="Whether all required columns are present.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="missing_columns",
                        param_type=ParameterType.ARRAY,
                        description="List of required columns missing from the file.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["file_reference", "required_columns"],
            optional_parameters=[],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="extract_rows",
            description="Extract structured records from an uploaded CSV file reference.",
            input_schema=ActionSchemaSpec(
                description="Parameters to extract CSV rows.",
                fields=[
                    _FILE_REFERENCE_FIELD,
                    _DELIMITER_FIELD,
                    ParameterFieldDefinition(
                        name="limit",
                        param_type=ParameterType.INTEGER,
                        description="Optional maximum number of rows to extract.",
                        required=False,
                    ),
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Extracted row records dataset reference.",
                fields=[
                    ParameterFieldDefinition(
                        name="dataset_reference",
                        param_type=ParameterType.STRING,
                        description="Internal dataset reference for downstream validation.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="rows",
                        param_type=ParameterType.ARRAY,
                        description="Extracted row records.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["file_reference"],
            optional_parameters=["delimiter", "limit"],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="parse_csv",
            description="Parse an uploaded CSV file (backward-compatible alias of read_csv).",
            input_schema=ActionSchemaSpec(
                description="Parameters to parse a CSV file.",
                fields=[_FILE_REFERENCE_FIELD, _DELIMITER_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Parsed CSV dataset metadata.",
                fields=[
                    ParameterFieldDefinition(
                        name="columns",
                        param_type=ParameterType.ARRAY,
                        description="Detected CSV columns.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["file_reference"],
            optional_parameters=["delimiter"],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
            backward_compatible_alias=True,
        ),
        ToolActionDefinition(
            action_id="export_csv",
            description="Prepare a proposed CSV export artifact inside workspace storage.",
            input_schema=ActionSchemaSpec(
                description="Parameters to prepare a CSV export.",
                fields=[
                    ParameterFieldDefinition(
                        name="dataset_reference",
                        param_type=ParameterType.STRING,
                        description="Internal dataset identifier to export.",
                        required=True,
                        value_format=ParameterFormat.FILE_REFERENCE,
                        min_length=3,
                        max_length=128,
                    )
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Generated internal CSV file reference.",
                fields=[
                    ParameterFieldDefinition(
                        name="file_reference",
                        param_type=ParameterType.STRING,
                        description="Internal workspace CSV artifact reference.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["dataset_reference"],
            optional_parameters=[],
            required_permissions=["files:write"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
            backward_compatible_alias=True,
        ),
    ],
)
