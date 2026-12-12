from datetime import datetime, timedelta, timezone
from typing import Any

from app.execution.policies import EXTERNAL_PLANNED_TOOLS, canonical_digest
from app.schemas.workflow import DetailedWorkflowStep

DEFAULT_APPROVAL_TTL_MINUTES = 60


class ApprovalManager:
    """Computes action digests, checks approvals, and enforces human approval pauses."""

    @staticmethod
    def compute_action_digest(
        *,
        workflow_version_id: str,
        step_id: str,
        tool: str,
        action: str,
        resolved_inputs: dict[str, Any],
    ) -> str:
        return canonical_digest(
            {
                "workflow_version_id": str(workflow_version_id),
                "step_id": step_id,
                "tool": tool,
                "action": action,
                "arguments": resolved_inputs,
            }
        )

    @staticmethod
    def requires_human_approval(step: DetailedWorkflowStep) -> tuple[bool, str | None]:
        if step.approval_requirement.required:
            return True, step.approval_requirement.reason or "Sensitive step requires human approval."
        # Extra defense-in-depth for external communication / write actions
        if step.tool.value in EXTERNAL_PLANNED_TOOLS and step.action.value in {
            "send_email",
            "send_confirmation",
            "send_message",
            "notify_channel",
            "send_notification",
            "post_alert",
            "append_rows",
            "update_rows",
            "upload_file",
            "create_folder",
        }:
            return True, "External mutation requires human approval."
        return False, None

    @staticmethod
    def default_expiration() -> datetime:
        return datetime.now(timezone.utc) + timedelta(minutes=DEFAULT_APPROVAL_TTL_MINUTES)

    @staticmethod
    def is_expired(expires_at: datetime | None) -> bool:
        if expires_at is None:
            return False
        now = datetime.now(timezone.utc)
        exp = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
        return now >= exp
