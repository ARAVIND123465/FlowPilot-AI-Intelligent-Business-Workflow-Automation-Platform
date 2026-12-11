from app.ai.structured_output.exceptions import StructuredOutputValidationError
from app.ai.tools.registry import ToolRegistryError, get_tool_registry
from app.schemas.workflow import (
    ApprovalRequirement,
    MissingInformation,
    PlannedAction,
    PlannedIntegration,
    PlannedTool,
    PlanningStatus,
    WorkflowPlan,
    WorkflowStep,
)

SUPPORTED_SCHEMA_VERSION = "1.0"

# Parameters containing external IDs/addresses that must never be invented by the model
GROUNDED_IDENTIFIER_KEYS: frozenset[str] = frozenset(
    {
        "spreadsheet_id",
        "sheet_id",
        "file_id",
        "folder_id",
        "recipient",
        "recipient_email",
        "to",
        "email",
        "channel",
        "channel_id",
        "api_key",
        "token",
        "password",
    }
)


def _detect_dependency_cycle(steps: list[WorkflowStep]) -> bool:
    adj: dict[int, list[int]] = {step.step_id: list(step.depends_on) for step in steps}
    state: dict[int, int] = {}  # 0=unvisited, 1=visiting, 2=visited

    def dfs(node: int) -> bool:
        mark = state.get(node, 0)
        if mark == 1:
            return True
        if mark == 2:
            return False

        state[node] = 1
        for dep in adj.get(node, ()):
            if dfs(dep):
                return True
        state[node] = 2
        return False

    return any(dfs(step.step_id) for step in steps)


def _check_ungrounded_parameters(
    steps: list[WorkflowStep],
    user_instruction: str,
) -> None:
    lowered_instruction = user_instruction.lower()
    for step in steps:
        for key, value in step.parameters.items():
            if key.lower() not in GROUNDED_IDENTIFIER_KEYS:
                continue
            if value is None:
                continue
            if isinstance(value, str):
                trimmed = value.strip()
                if not trimmed:
                    continue
                if trimmed.lower() not in lowered_instruction:
                    raise StructuredOutputValidationError(
                        f"Step {step.step_id} invented an ungrounded value for '{key}' not present in the user instruction."
                    )


def _collect_missing_parameters(
    steps: list[WorkflowStep],
    existing_missing: list[MissingInformation],
) -> list[MissingInformation]:
    items = list(existing_missing)
    seen_fields = {item.field_name.lower() for item in items}

    def add_missing(field_name: str, description: str, step_id: int) -> None:
        if field_name.lower() not in seen_fields:
            seen_fields.add(field_name.lower())
            items.append(
                MissingInformation(
                    field_name=field_name,
                    description=description,
                    step_id=step_id,
                )
            )

    for step in steps:
        params = step.parameters
        if step.tool == PlannedTool.GOOGLE_SHEETS and not params.get("spreadsheet_id"):
            add_missing(
                "spreadsheet_id",
                "Target Google Sheets spreadsheet ID or URL.",
                step.step_id,
            )
        elif step.tool == PlannedTool.GMAIL and step.action in (
            PlannedAction.SEND_CONFIRMATION,
            PlannedAction.SEND_EMAIL,
        ):
            if not params.get("email_template") and not params.get("subject"):
                add_missing(
                    "email_template",
                    "Email subject and message template for customer confirmation.",
                    step.step_id,
                )
        elif (
            step.tool == PlannedTool.GOOGLE_DRIVE
            and step.action == PlannedAction.UPLOAD_FILE
            and not params.get("destination_folder")
            and not params.get("folder_id")
        ):
            add_missing(
                "destination_folder",
                "Target Google Drive folder name or folder ID.",
                step.step_id,
            )
        elif (
            step.tool == PlannedTool.SLACK
            and not params.get("channel")
            and not params.get("channel_id")
        ):
            add_missing(
                "slack_channel",
                "Destination Slack channel name (e.g. #ops-alerts).",
                step.step_id,
            )

    return items


def validate_and_enforce_workflow(
    plan: WorkflowPlan,
    *,
    user_instruction: str,
) -> WorkflowPlan:
    """Validate structural invariants and deterministically enforce business constraints."""
    if plan.schema_version != SUPPORTED_SCHEMA_VERSION:
        raise StructuredOutputValidationError(
            f"Unsupported workflow schema version '{plan.schema_version}'."
        )

    if plan.planning_status == PlanningStatus.UNSUPPORTED:
        if plan.steps:
            raise StructuredOutputValidationError(
                "Unsupported workflow requests must not include executable workflow steps."
            )
        return plan.model_copy(
            update={
                "required_integrations": [],
                "approval_requirement": ApprovalRequirement(
                    required=False,
                    reason="Request is unsupported and cannot be planned.",
                    actions_requiring_approval=[],
                ),
            }
        )

    if not plan.steps:
        raise StructuredOutputValidationError(
            "A planned workflow must contain at least one valid workflow step."
        )

    # 1. Duplicate step_id check
    step_ids = [step.step_id for step in plan.steps]
    if len(step_ids) != len(set(step_ids)):
        raise StructuredOutputValidationError(
            "Workflow contains duplicate step_id values."
        )
    valid_id_set = set(step_ids)

    # 2. Authoritative ToolRegistry tool + action check and dependency existence check
    registry = get_tool_registry()
    for step in plan.steps:
        try:
            registry.validate_tool_action(step.tool.value, step.action.value)
        except ToolRegistryError as exc:
            raise StructuredOutputValidationError(str(exc)) from exc

        for dep_id in step.depends_on:
            if dep_id == step.step_id:
                raise StructuredOutputValidationError(
                    f"Step {step.step_id} cannot depend on itself."
                )
            if dep_id not in valid_id_set:
                raise StructuredOutputValidationError(
                    f"Step {step.step_id} references non-existent dependency step_id {dep_id}."
                )

    # 3. Circular dependency check
    if _detect_dependency_cycle(plan.steps):
        raise StructuredOutputValidationError(
            "Workflow contains a circular step dependency."
        )

    # 4. Prevent invented IDs/emails/credentials
    _check_ungrounded_parameters(plan.steps, user_instruction)

    # 5. Synchronize required external integrations from registered tool metadata
    derived_integrations: list[PlannedIntegration] = []
    for step in plan.steps:
        tool_def = registry.get_tool(step.tool.value)
        if tool_def.required_integration:
            integration = PlannedIntegration(tool_def.required_integration)
            if integration not in derived_integrations:
                derived_integrations.append(integration)

    # 6. Deterministically enforce human approval using ToolRegistry approval policies
    sensitive_actions = [
        f"{step.tool.value}.{step.action.value}"
        for step in plan.steps
        if registry.get_approval_policy(step.tool.value, step.action.value).requires_approval
    ]
    if sensitive_actions:
        existing_actions = set(plan.approval_requirement.actions_requiring_approval)
        merged_actions = list(
            dict.fromkeys([*plan.approval_requirement.actions_requiring_approval, *sensitive_actions])
        )
        reason = plan.approval_requirement.reason or (
            "Human approval is required before sending external communications or modifying business records."
        )
        enforced_approval = ApprovalRequirement(
            required=True,
            reason=reason,
            actions_requiring_approval=merged_actions if existing_actions or sensitive_actions else [],
        )
    else:
        enforced_approval = plan.approval_requirement

    # 7. Ensure missing parameters are explicitly surfaced and planning_status reflects clarification
    merged_missing = _collect_missing_parameters(plan.steps, plan.missing_information)
    next_status = (
        PlanningStatus.CLARIFICATION_REQUIRED
        if merged_missing
        else plan.planning_status
    )

    return plan.model_copy(
        update={
            "planning_status": next_status,
            "required_integrations": derived_integrations,
            "missing_information": merged_missing,
            "approval_requirement": enforced_approval,
        }
    )
