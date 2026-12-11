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
    description="Internal FlowPilot uploaded Excel (.xlsx/.xls) file identifier. Never an arbitrary OS path.",
    required=True,
    value_format=ParameterFormat.FILE_REFERENCE,
    min_length=3,
    max_length=128,
)

_SHEET_NAME_FIELD = ParameterFieldDefinition(
    name="sheet_name",
    param_type=ParameterType.STRING,
    description="Optional Excel worksheet name.",
    required=False,
    min_length=1,
    max_length=100,
)

_REQUIRED_COLUMNS_FIELD = ParameterFieldDefinition(
    name="required_columns",
    param_type=ParameterType.ARRAY,
    description="List of required column names in the Excel worksheet.",
    required=True,
)

EXCEL_PROCESSOR_TOOL = ToolDefinition(
    tool_id="excel_processor",
    tool_name="Excel Processor",
    description=(
        "Read workbooks, list sheets, validate columns, and extract rows from uploaded Excel (.xlsx/.xls) "
        "files via internal file references. File execution engine is planned."
    ),
    category=ToolCategory.FILE_PROCESSING,
    required_integration=None,
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        ToolActionDefinition(
            action_id="read_excel",
            description="Read headers and row summary from an uploaded Excel workbook reference.",
            input_schema=ActionSchemaSpec(
                description="Parameters to read an Excel file reference.",
                fields=[_FILE_REFERENCE_FIELD, _SHEET_NAME_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Workbook sheet summary and extracted column names.",
                fields=[
                    ParameterFieldDefinition(
                        name="sheets",
                        param_type=ParameterType.ARRAY,
                        description="Worksheet names present in the workbook.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="row_count",
                        param_type=ParameterType.INTEGER,
                        description="Rows in selected worksheet.",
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
            optional_parameters=["sheet_name"],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="list_sheets",
            description="List worksheet tab names in an uploaded Excel workbook.",
            input_schema=ActionSchemaSpec(
                description="Parameters to list Excel worksheets.",
                fields=[_FILE_REFERENCE_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="List of worksheet names.",
                fields=[
                    ParameterFieldDefinition(
                        name="sheets",
                        param_type=ParameterType.ARRAY,
                        description="Worksheet tab names.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["file_reference"],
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
            description="Extract structured records from a specified Excel worksheet.",
            input_schema=ActionSchemaSpec(
                description="Parameters to extract Excel worksheet rows.",
                fields=[
                    _FILE_REFERENCE_FIELD,
                    _SHEET_NAME_FIELD,
                    ParameterFieldDefinition(
                        name="limit",
                        param_type=ParameterType.INTEGER,
                        description="Optional maximum number of rows to extract.",
                        required=False,
                    ),
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Internal dataset reference and extracted Excel rows.",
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
            optional_parameters=["sheet_name", "limit"],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="validate_columns",
            description="Validate required column headers in an uploaded Excel worksheet.",
            input_schema=ActionSchemaSpec(
                description="Parameters to validate Excel worksheet columns.",
                fields=[_FILE_REFERENCE_FIELD, _REQUIRED_COLUMNS_FIELD, _SHEET_NAME_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Excel column validation status.",
                fields=[
                    ParameterFieldDefinition(
                        name="is_valid",
                        param_type=ParameterType.BOOLEAN,
                        description="Whether all required columns exist.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="missing_columns",
                        param_type=ParameterType.ARRAY,
                        description="Missing required column names.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["file_reference", "required_columns"],
            optional_parameters=["sheet_name"],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="parse_excel",
            description="Parse an uploaded Excel workbook (backward-compatible alias of read_excel).",
            input_schema=ActionSchemaSpec(
                description="Parameters to parse an Excel file.",
                fields=[_FILE_REFERENCE_FIELD, _SHEET_NAME_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Parsed Excel workbook summary.",
                fields=[
                    ParameterFieldDefinition(
                        name="sheets",
                        param_type=ParameterType.ARRAY,
                        description="Worksheet names.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["file_reference"],
            optional_parameters=["sheet_name"],
            required_permissions=["files:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
            backward_compatible_alias=True,
        ),
        ToolActionDefinition(
            action_id="export_excel",
            description="Prepare a proposed Excel workbook export inside workspace storage.",
            input_schema=ActionSchemaSpec(
                description="Parameters to prepare an Excel export.",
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
                description="Generated internal Excel file reference.",
                fields=[
                    ParameterFieldDefinition(
                        name="file_reference",
                        param_type=ParameterType.STRING,
                        description="Internal Excel artifact reference.",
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
