from app.ai.tools.base import (
    ApprovalPolicySummary,
    ToolActionDefinition,
    ToolDefinition,
    ToolRiskLevel,
)

# Actions that must always be elevated to at least MEDIUM risk and require human approval
APPROVAL_REQUIRED_ACTIONS: frozenset[tuple[str, str]] = frozenset(
    {
        ("google_sheets", "append_rows"),
        ("google_sheets", "update_rows"),
        ("gmail", "send_email"),
        ("gmail", "send_confirmation"),
        ("slack", "send_message"),
        ("slack", "notify_channel"),
        ("slack", "send_notification"),
        ("slack", "post_alert"),
        ("google_drive", "upload_file"),
        ("google_drive", "create_folder"),
    }
)

HIGH_RISK_ACTIONS: frozenset[tuple[str, str]] = frozenset(
    {
        ("gmail", "send_email"),
        ("gmail", "send_confirmation"),
    }
)

UNSUPPORTED_DESTRUCTIVE_KEYWORDS: tuple[str, ...] = (
    "delete_database",
    "drop_table",
    "truncate_table",
    "execute_sql",
    "raw_sql",
    "delete_customer_records",
    "delete_file",
    "exec_shell",
    "run_python",
)


def is_unsupported_operation_name(operation: str) -> bool:
    """Detect explicitly unsupported destructive or arbitrary execution operations."""
    lowered = operation.strip().lower()
    return any(keyword in lowered for keyword in UNSUPPORTED_DESTRUCTIVE_KEYWORDS)


def evaluate_approval_policy(
    tool: ToolDefinition,
    action: ToolActionDefinition,
) -> ApprovalPolicySummary:
    """Deterministically evaluate risk level and approval policy via backend rules."""
    pair = (tool.tool_id, action.action_id)

    effective_risk = action.risk_level
    if pair in HIGH_RISK_ACTIONS:
        effective_risk = ToolRiskLevel.HIGH
    elif pair in APPROVAL_REQUIRED_ACTIONS and effective_risk == ToolRiskLevel.LOW:
        effective_risk = ToolRiskLevel.MEDIUM

    requires_approval = (
        action.requires_approval
        or action.modifies_external_data
        or pair in APPROVAL_REQUIRED_ACTIONS
        or effective_risk == ToolRiskLevel.HIGH
    )

    if effective_risk == ToolRiskLevel.HIGH:
        reason = (
            f"High-risk external action '{tool.tool_id}.{action.action_id}' sends external communications "
            "and always requires human approval before execution."
        )
    elif requires_approval:
        reason = (
            f"Action '{tool.tool_id}.{action.action_id}' writes to external state or notifies external teams "
            "and requires human approval."
        )
    else:
        reason = (
            f"Read-only or local analytical action '{tool.tool_id}.{action.action_id}' is low risk; "
            "execution still depends on implementation status and workspace permissions."
        )

    return ApprovalPolicySummary(
        tool_id=tool.tool_id,
        action_id=action.action_id,
        risk_level=effective_risk,
        requires_approval=requires_approval,
        modifies_external_data=action.modifies_external_data,
        is_unsupported=False,
        policy_reason=reason,
    )
