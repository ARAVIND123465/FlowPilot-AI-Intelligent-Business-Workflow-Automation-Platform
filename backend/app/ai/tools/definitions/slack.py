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

_CHANNEL_ID_FIELD = ParameterFieldDefinition(
    name="channel_id",
    param_type=ParameterType.STRING,
    description="Target Slack channel identifier or name (for example '#ops-alerts' or 'C0123456').",
    required=True,
    value_format=ParameterFormat.CHANNEL_ID,
    min_length=2,
    max_length=80,
)

_MESSAGE_FIELD = ParameterFieldDefinition(
    name="message",
    param_type=ParameterType.STRING,
    description="Notification message body to post to Slack.",
    required=True,
    min_length=1,
    max_length=4000,
)


def _slack_action(
    action_id: str,
    description: str,
    *,
    alias: bool = False,
) -> ToolActionDefinition:
    return ToolActionDefinition(
        action_id=action_id,
        description=description,
        input_schema=ActionSchemaSpec(
            description="Parameters to post a Slack notification message.",
            fields=[_CHANNEL_ID_FIELD, _MESSAGE_FIELD],
        ),
        output_schema=ActionSchemaSpec(
            description="Slack message delivery receipt metadata.",
            fields=[
                ParameterFieldDefinition(
                    name="channel_id",
                    param_type=ParameterType.STRING,
                    description="Target Slack channel ID.",
                    required=True,
                ),
                ParameterFieldDefinition(
                    name="message_ts",
                    param_type=ParameterType.STRING,
                    description="Slack message timestamp identifier.",
                    required=True,
                ),
            ],
        ),
        required_parameters=["channel_id", "message"],
        optional_parameters=[],
        required_permissions=["slack:write"],
        risk_level=ToolRiskLevel.MEDIUM,
        requires_approval=True,
        modifies_external_data=True,
        supports_retry=True,
        is_idempotent=False,
        backward_compatible_alias=alias,
    )


SLACK_TOOL = ToolDefinition(
    tool_id="slack",
    tool_name="Slack",
    description=(
        "Send team messages and workflow failure alerts to Slack channels. "
        "External Slack delivery is planned and requires human approval."
    ),
    category=ToolCategory.COMMUNICATION,
    required_integration="slack",
    implementation_status=ToolImplementationStatus.PLANNED,
    version="1.0.0",
    supported_actions=[
        _slack_action(
            "send_message",
            "Post a message to a Slack channel (external notification; approval required).",
        ),
        _slack_action(
            "notify_channel",
            "Notify a Slack channel about workflow status or alerts (approval required).",
        ),
        _slack_action(
            "send_notification",
            "Send a workflow notification to Slack (backward-compatible alias; approval required).",
            alias=True,
        ),
        _slack_action(
            "post_alert",
            "Post an operational alert to Slack (backward-compatible alias; approval required).",
            alias=True,
        ),
    ],
)
