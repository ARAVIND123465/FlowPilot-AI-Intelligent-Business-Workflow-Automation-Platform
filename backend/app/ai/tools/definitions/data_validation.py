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
    description="Internal FlowPilot dataset reference produced by a file or sheet read step.",
    required=True,
    value_format=ParameterFormat.FILE_REFERENCE,
    min_length=3,
    max_length=128,
)

_REQUIRED_COLUMNS_FIELD = ParameterFieldDefinition(
    name="required_columns",
    param_type=ParameterType.ARRAY,
    description="Required business columns to verify on each record.",
    required=False,
)

_MATCHING_COLUMNS_FIELD = ParameterFieldDefinition(
    name="matching_columns",
    param_type=ParameterType.ARRAY,
    description="Key columns used to compare records for duplicate detection (e.g. ['order_id', 'customer_email']).",
    required=True,
)

_VALIDATION_RULES_FIELD = ParameterFieldDefinition(
    name="validation_rules",
    param_type=ParameterType.OBJECT,
    description="Optional structured field validation rules.",
    required=False,
)

DATA_VALIDATION_TOOL = ToolDefinition(
    tool_id="data_validation",
    tool_name="Data Validation & Quality Engine",
    description=(
        "Validate records, detect or filter duplicates onto a proposed result dataset (without deleting "
        "source records), identify missing values, and verify email syntax. Execution logic is planned."
    ),
    category=ToolCategory.DATA_PROCESSING,
    required_integration=None,
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        ToolActionDefinition(
            action_id="validate_records",
            description="Validate business records against required columns and validation rules.",
            input_schema=ActionSchemaSpec(
                description="Parameters to validate dataset records.",
                fields=[_DATASET_REF_FIELD, _REQUIRED_COLUMNS_FIELD, _VALIDATION_RULES_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Validation counts and flagged row diagnostics.",
                fields=[
                    ParameterFieldDefinition(
                        name="valid_count",
                        param_type=ParameterType.INTEGER,
                        description="Number of valid records.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="invalid_count",
                        param_type=ParameterType.INTEGER,
                        description="Number of invalid records.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="errors",
                        param_type=ParameterType.ARRAY,
                        description="Row-level validation error details.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="dataset_reference",
                        param_type=ParameterType.STRING,
                        description="Validated dataset reference passed to downstream actions.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["dataset_reference"],
            optional_parameters=["required_columns", "validation_rules"],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="detect_duplicates",
            description="Detect repeated/duplicate records using specified matching columns (read-only).",
            input_schema=ActionSchemaSpec(
                description="Parameters for duplicate detection.",
                fields=[_DATASET_REF_FIELD, _MATCHING_COLUMNS_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Detected duplicate groups and counts.",
                fields=[
                    ParameterFieldDefinition(
                        name="duplicate_count",
                        param_type=ParameterType.INTEGER,
                        description="Number of duplicate records found.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="duplicate_groups",
                        param_type=ParameterType.ARRAY,
                        description="Grouped duplicate key matches.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="dataset_reference",
                        param_type=ParameterType.STRING,
                        description="Annotated dataset reference passed to duplicate filtering or reporting.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["dataset_reference", "matching_columns"],
            optional_parameters=[],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="filter_duplicates",
            description=(
                "Produce a new deduplicated proposed result dataset in memory/staging without deleting "
                "or mutating original source records."
            ),
            input_schema=ActionSchemaSpec(
                description="Parameters to build a deduplicated proposed result dataset.",
                fields=[_DATASET_REF_FIELD, _MATCHING_COLUMNS_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Reference to the proposed deduplicated output dataset.",
                fields=[
                    ParameterFieldDefinition(
                        name="proposed_dataset_reference",
                        param_type=ParameterType.STRING,
                        description="New proposed dataset reference (source dataset remains untouched).",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="removed_duplicate_count",
                        param_type=ParameterType.INTEGER,
                        description="Count of duplicates excluded from the proposed output.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["dataset_reference", "matching_columns"],
            optional_parameters=[],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="identify_missing_values",
            description="Scan a dataset for blank or missing values across required columns.",
            input_schema=ActionSchemaSpec(
                description="Parameters to detect missing field values.",
                fields=[_DATASET_REF_FIELD, _REQUIRED_COLUMNS_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Summary of columns and rows containing missing values.",
                fields=[
                    ParameterFieldDefinition(
                        name="missing_value_count",
                        param_type=ParameterType.INTEGER,
                        description="Total missing cells found.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="affected_rows",
                        param_type=ParameterType.ARRAY,
                        description="Row indices with missing required fields.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["dataset_reference"],
            optional_parameters=["required_columns"],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="validate_email_format",
            description="Verify email syntax validity across an email column in a dataset.",
            input_schema=ActionSchemaSpec(
                description="Parameters to validate email format in a dataset.",
                fields=[
                    _DATASET_REF_FIELD,
                    ParameterFieldDefinition(
                        name="email_column",
                        param_type=ParameterType.STRING,
                        description="Column name holding customer email addresses (defaults to 'customer_email').",
                        required=False,
                        default="customer_email",
                    ),
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Email syntax validation summary.",
                fields=[
                    ParameterFieldDefinition(
                        name="invalid_email_count",
                        param_type=ParameterType.INTEGER,
                        description="Number of invalid email values detected.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["dataset_reference"],
            optional_parameters=["email_column"],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="validate_orders",
            description="Validate standard customer order columns (backward-compatible alias).",
            input_schema=ActionSchemaSpec(
                description="Parameters to validate order dataset records.",
                fields=[_DATASET_REF_FIELD, _REQUIRED_COLUMNS_FIELD, _VALIDATION_RULES_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Order validation summary.",
                fields=[
                    ParameterFieldDefinition(
                        name="valid_count",
                        param_type=ParameterType.INTEGER,
                        description="Valid orders count.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["dataset_reference"],
            optional_parameters=["required_columns", "validation_rules"],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
            backward_compatible_alias=True,
        ),
        ToolActionDefinition(
            action_id="validate_schema",
            description="Validate schema columns against rules (backward-compatible alias).",
            input_schema=ActionSchemaSpec(
                description="Parameters to validate dataset schema.",
                fields=[_DATASET_REF_FIELD, _REQUIRED_COLUMNS_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Schema check result.",
                fields=[
                    ParameterFieldDefinition(
                        name="is_valid",
                        param_type=ParameterType.BOOLEAN,
                        description="Schema validity flag.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["dataset_reference"],
            optional_parameters=["required_columns"],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
            backward_compatible_alias=True,
        ),
        ToolActionDefinition(
            action_id="summarize_records",
            description="Summarize record counts and totals (backward-compatible alias).",
            input_schema=ActionSchemaSpec(
                description="Parameters to summarize dataset records.",
                fields=[_DATASET_REF_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Aggregated record statistics.",
                fields=[
                    ParameterFieldDefinition(
                        name="record_count",
                        param_type=ParameterType.INTEGER,
                        description="Total record count.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["dataset_reference"],
            optional_parameters=[],
            required_permissions=["data:validate"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
            backward_compatible_alias=True,
        ),
    ],
)
