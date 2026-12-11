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

_SPREADSHEET_ID_FIELD = ParameterFieldDefinition(
    name="spreadsheet_id",
    param_type=ParameterType.STRING,
    description="Target Google Sheets spreadsheet identifier.",
    required=True,
    value_format=ParameterFormat.SPREADSHEET_ID,
    min_length=3,
    max_length=128,
)

_SHEET_NAME_FIELD = ParameterFieldDefinition(
    name="sheet_name",
    param_type=ParameterType.STRING,
    description="Optional worksheet tab name inside the spreadsheet.",
    required=False,
    min_length=1,
    max_length=100,
)

_RANGE_FIELD = ParameterFieldDefinition(
    name="range",
    param_type=ParameterType.STRING,
    description="Optional A1-notation cell range (for example 'A1:G100').",
    required=False,
    min_length=2,
    max_length=64,
)

GOOGLE_SHEETS_TOOL = ToolDefinition(
    tool_id="google_sheets",
    tool_name="Google Sheets",
    description=(
        "Read, inspect columns, append, and update rows in business Google Sheets spreadsheets. "
        "External API connector is planned and not live-connected."
    ),
    category=ToolCategory.DATA_SOURCE,
    required_integration="google_sheets",
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        ToolActionDefinition(
            action_id="read_rows",
            description="Read rows from a Google Sheets worksheet (read-only).",
            input_schema=ActionSchemaSpec(
                description="Parameters to read spreadsheet rows.",
                fields=[_SPREADSHEET_ID_FIELD, _SHEET_NAME_FIELD, _RANGE_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Returned rows and column headers from the worksheet.",
                fields=[
                    ParameterFieldDefinition(
                        name="columns",
                        param_type=ParameterType.ARRAY,
                        description="Ordered column header names.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="rows",
                        param_type=ParameterType.ARRAY,
                        description="Extracted spreadsheet row records.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="row_count",
                        param_type=ParameterType.INTEGER,
                        description="Number of rows returned.",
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
            required_parameters=["spreadsheet_id"],
            optional_parameters=["sheet_name", "range"],
            required_permissions=["google_sheets:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="get_columns",
            description="Retrieve column headers from a Google Sheets worksheet (read-only).",
            input_schema=ActionSchemaSpec(
                description="Parameters to fetch spreadsheet column headers.",
                fields=[_SPREADSHEET_ID_FIELD, _SHEET_NAME_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Column headers found in the target worksheet.",
                fields=[
                    ParameterFieldDefinition(
                        name="columns",
                        param_type=ParameterType.ARRAY,
                        description="List of worksheet column names.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["spreadsheet_id"],
            optional_parameters=["sheet_name"],
            required_permissions=["google_sheets:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="append_rows",
            description="Append new business rows to a Google Sheets worksheet (requires approval).",
            input_schema=ActionSchemaSpec(
                description="Parameters to append new rows to a spreadsheet.",
                fields=[
                    _SPREADSHEET_ID_FIELD,
                    _SHEET_NAME_FIELD,
                    ParameterFieldDefinition(
                        name="rows",
                        param_type=ParameterType.ARRAY,
                        description="List of row objects or cell arrays to append.",
                        required=True,
                    ),
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Summary of appended row count and updated range.",
                fields=[
                    ParameterFieldDefinition(
                        name="updated_rows",
                        param_type=ParameterType.INTEGER,
                        description="Number of rows appended.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="updated_range",
                        param_type=ParameterType.STRING,
                        description="Target range written to the sheet.",
                        required=False,
                    ),
                ],
            ),
            required_parameters=["spreadsheet_id", "rows"],
            optional_parameters=["sheet_name"],
            required_permissions=["google_sheets:write"],
            risk_level=ToolRiskLevel.MEDIUM,
            requires_approval=True,
            modifies_external_data=True,
            supports_retry=False,
            is_idempotent=False,
        ),
        ToolActionDefinition(
            action_id="update_rows",
            description="Update existing cell values in a Google Sheets range (requires approval).",
            input_schema=ActionSchemaSpec(
                description="Parameters to update cells in a spreadsheet.",
                fields=[
                    _SPREADSHEET_ID_FIELD,
                    _SHEET_NAME_FIELD,
                    ParameterFieldDefinition(
                        name="range",
                        param_type=ParameterType.STRING,
                        description="Target A1-notation cell range to update.",
                        required=True,
                        min_length=2,
                        max_length=64,
                    ),
                    ParameterFieldDefinition(
                        name="values",
                        param_type=ParameterType.ARRAY,
                        description="2D array or row values to write into the target range.",
                        required=True,
                    ),
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Summary of updated spreadsheet cells.",
                fields=[
                    ParameterFieldDefinition(
                        name="updated_cells",
                        param_type=ParameterType.INTEGER,
                        description="Count of updated cells.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["spreadsheet_id", "range", "values"],
            optional_parameters=["sheet_name"],
            required_permissions=["google_sheets:write"],
            risk_level=ToolRiskLevel.MEDIUM,
            requires_approval=True,
            modifies_external_data=True,
            supports_retry=True,
            is_idempotent=True,
        ),
    ],
)
