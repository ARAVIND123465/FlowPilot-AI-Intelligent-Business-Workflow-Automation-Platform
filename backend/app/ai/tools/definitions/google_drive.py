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

_FOLDER_ID_FIELD = ParameterFieldDefinition(
    name="folder_id",
    param_type=ParameterType.STRING,
    description="Target Google Drive folder identifier.",
    required=False,
    value_format=ParameterFormat.FOLDER_ID,
    min_length=2,
    max_length=128,
)

_FILE_ID_FIELD = ParameterFieldDefinition(
    name="file_id",
    param_type=ParameterType.STRING,
    description="Target Google Drive file identifier.",
    required=True,
    value_format=ParameterFormat.FILE_ID,
    min_length=2,
    max_length=128,
)

_FILE_NAME_FIELD = ParameterFieldDefinition(
    name="file_name",
    param_type=ParameterType.STRING,
    description="Target display file name in Google Drive.",
    required=True,
    min_length=1,
    max_length=255,
)

_FILE_REF_FIELD = ParameterFieldDefinition(
    name="file_reference",
    param_type=ParameterType.STRING,
    description="Internal FlowPilot workspace file identifier (not an arbitrary filesystem path).",
    required=True,
    value_format=ParameterFormat.FILE_REFERENCE,
    min_length=3,
    max_length=128,
)

GOOGLE_DRIVE_TOOL = ToolDefinition(
    tool_id="google_drive",
    tool_name="Google Drive",
    description=(
        "List, read, and upload business documents in Google Drive. "
        "Destructive file deletion is intentionally unsupported; Drive API connector is planned."
    ),
    category=ToolCategory.DOCUMENT_MANAGEMENT,
    required_integration="google_drive",
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        ToolActionDefinition(
            action_id="list_files",
            description="List files inside a Google Drive folder (read-only).",
            input_schema=ActionSchemaSpec(
                description="Parameters to list Google Drive files.",
                fields=[_FOLDER_ID_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="List of matching Drive file metadata records.",
                fields=[
                    ParameterFieldDefinition(
                        name="files",
                        param_type=ParameterType.ARRAY,
                        description="File metadata records (id, name, mime_type).",
                        required=True,
                    )
                ],
            ),
            required_parameters=[],
            optional_parameters=["folder_id"],
            required_permissions=["google_drive:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="read_file",
            description="Read metadata or contents of a file from Google Drive (read-only).",
            input_schema=ActionSchemaSpec(
                description="Parameters to read a Google Drive file.",
                fields=[_FILE_ID_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="File content reference and metadata.",
                fields=[
                    ParameterFieldDefinition(
                        name="file_name",
                        param_type=ParameterType.STRING,
                        description="Retrieved file name.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="file_reference",
                        param_type=ParameterType.STRING,
                        description="Internal workspace reference for downstream processing.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["file_id"],
            optional_parameters=[],
            required_permissions=["google_drive:read"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="upload_file",
            description="Upload a business file or report to Google Drive (requires approval).",
            input_schema=ActionSchemaSpec(
                description="Parameters to upload a file into Google Drive.",
                fields=[
                    _FILE_NAME_FIELD,
                    _FILE_REF_FIELD,
                    ParameterFieldDefinition(
                        name="folder_id",
                        param_type=ParameterType.STRING,
                        description="Destination Google Drive folder identifier.",
                        required=True,
                        value_format=ParameterFormat.FOLDER_ID,
                        min_length=2,
                        max_length=128,
                    ),
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Uploaded Google Drive file metadata.",
                fields=[
                    ParameterFieldDefinition(
                        name="file_id",
                        param_type=ParameterType.STRING,
                        description="Assigned Google Drive file identifier.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="web_view_link",
                        param_type=ParameterType.STRING,
                        description="Drive link once connected and uploaded.",
                        required=False,
                    ),
                ],
            ),
            required_parameters=["folder_id", "file_name", "file_reference"],
            optional_parameters=[],
            required_permissions=["google_drive:write"],
            risk_level=ToolRiskLevel.MEDIUM,
            requires_approval=True,
            modifies_external_data=True,
            supports_retry=True,
            is_idempotent=False,
        ),
        ToolActionDefinition(
            action_id="create_folder",
            description="Create a folder in Google Drive (backward-compatible action; requires approval).",
            input_schema=ActionSchemaSpec(
                description="Parameters to create a Google Drive folder.",
                fields=[
                    ParameterFieldDefinition(
                        name="folder_name",
                        param_type=ParameterType.STRING,
                        description="Name of the folder to create.",
                        required=True,
                        min_length=1,
                        max_length=120,
                    ),
                    _FOLDER_ID_FIELD,
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Created folder identifier.",
                fields=[
                    ParameterFieldDefinition(
                        name="folder_id",
                        param_type=ParameterType.STRING,
                        description="Assigned Drive folder identifier.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["folder_name"],
            optional_parameters=["folder_id"],
            required_permissions=["google_drive:write"],
            risk_level=ToolRiskLevel.MEDIUM,
            requires_approval=True,
            modifies_external_data=True,
            supports_retry=False,
            is_idempotent=False,
            backward_compatible_alias=True,
        ),
    ],
)
