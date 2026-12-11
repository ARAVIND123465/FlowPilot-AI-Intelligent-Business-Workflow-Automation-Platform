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

_RECIPIENT_FIELD = ParameterFieldDefinition(
    name="recipient",
    param_type=ParameterType.STRING,
    description="Recipient business email address.",
    required=True,
    value_format=ParameterFormat.EMAIL,
    min_length=5,
    max_length=254,
)

_SUBJECT_FIELD = ParameterFieldDefinition(
    name="subject",
    param_type=ParameterType.STRING,
    description="Email subject line.",
    required=True,
    min_length=1,
    max_length=200,
)

_BODY_FIELD = ParameterFieldDefinition(
    name="body",
    param_type=ParameterType.STRING,
    description="Email message body text.",
    required=True,
    min_length=1,
    max_length=10000,
)

_ATTACHMENTS_FIELD = ParameterFieldDefinition(
    name="attachments",
    param_type=ParameterType.ARRAY,
    description="Optional list of internal file references to attach (never raw filesystem paths).",
    required=False,
)

GMAIL_TOOL = ToolDefinition(
    tool_id="gmail",
    tool_name="Gmail",
    description=(
        "Prepare local email content or send business emails via Gmail. "
        "Distinguishes local content preparation from creating live Gmail drafts; connector is planned."
    ),
    category=ToolCategory.COMMUNICATION,
    required_integration="gmail",
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        ToolActionDefinition(
            action_id="draft_email",
            description=(
                "Prepare structured email content locally (does not create a live draft in a Gmail "
                "account until Gmail OAuth is connected)."
            ),
            input_schema=ActionSchemaSpec(
                description="Parameters for preparing local email draft content.",
                fields=[_RECIPIENT_FIELD, _SUBJECT_FIELD, _BODY_FIELD, _ATTACHMENTS_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Locally prepared email draft preview.",
                fields=[
                    ParameterFieldDefinition(
                        name="draft_preview",
                        param_type=ParameterType.OBJECT,
                        description="Structured preview of recipient, subject, and body (not synced to Gmail).",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="synced_to_gmail",
                        param_type=ParameterType.BOOLEAN,
                        description="Always false while Gmail integration is planned.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["recipient", "subject", "body"],
            optional_parameters=["attachments"],
            required_permissions=["gmail:compose_local"],
            risk_level=ToolRiskLevel.LOW,
            requires_approval=False,
            modifies_external_data=False,
            supports_retry=True,
            is_idempotent=True,
        ),
        ToolActionDefinition(
            action_id="send_email",
            description="Send an external business email via Gmail (high risk, human approval required).",
            input_schema=ActionSchemaSpec(
                description="Parameters to send an email via Gmail.",
                fields=[_RECIPIENT_FIELD, _SUBJECT_FIELD, _BODY_FIELD, _ATTACHMENTS_FIELD],
            ),
            output_schema=ActionSchemaSpec(
                description="Dispatch metadata returned once Gmail delivery is implemented and approved.",
                fields=[
                    ParameterFieldDefinition(
                        name="message_id",
                        param_type=ParameterType.STRING,
                        description="External Gmail message identifier.",
                        required=True,
                    ),
                    ParameterFieldDefinition(
                        name="delivery_status",
                        param_type=ParameterType.STRING,
                        description="Delivery status string.",
                        required=True,
                    ),
                ],
            ),
            required_parameters=["recipient", "subject", "body"],
            optional_parameters=["attachments"],
            required_permissions=["gmail:send"],
            risk_level=ToolRiskLevel.HIGH,
            requires_approval=True,
            modifies_external_data=True,
            supports_retry=False,
            is_idempotent=False,
        ),
        ToolActionDefinition(
            action_id="send_confirmation",
            description=(
                "Send customer order confirmation email via Gmail (backward-compatible alias of send_email; "
                "high risk, human approval required)."
            ),
            input_schema=ActionSchemaSpec(
                description="Parameters for sending confirmation email.",
                fields=[
                    _RECIPIENT_FIELD,
                    _SUBJECT_FIELD,
                    _BODY_FIELD,
                    ParameterFieldDefinition(
                        name="email_template",
                        param_type=ParameterType.STRING,
                        description="Optional named confirmation email template.",
                        required=False,
                    ),
                ],
            ),
            output_schema=ActionSchemaSpec(
                description="Confirmation email dispatch metadata.",
                fields=[
                    ParameterFieldDefinition(
                        name="message_id",
                        param_type=ParameterType.STRING,
                        description="External Gmail message identifier.",
                        required=True,
                    )
                ],
            ),
            required_parameters=["recipient", "subject", "body"],
            optional_parameters=["email_template"],
            required_permissions=["gmail:send"],
            risk_level=ToolRiskLevel.HIGH,
            requires_approval=True,
            modifies_external_data=True,
            supports_retry=False,
            is_idempotent=False,
            backward_compatible_alias=True,
        ),
    ],
)
