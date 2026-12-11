from app.ai.tools.registry import ToolRegistry, ToolRegistryError, get_tool_registry
from app.schemas.workflow import (
    ApprovalRequirement,
    DetailedWorkflowStep,
    StepApprovalPolicy,
)


class ApprovalPlanner:
    """Enforces backend approval policies across every workflow step without trusting LLM decisions."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self._registry = registry or get_tool_registry()

    def evaluate_step_policy(self, tool_id: str, action_id: str) -> StepApprovalPolicy:
        """Compute authoritative StepApprovalPolicy directly from ToolRegistry."""
        try:
            policy = self._registry.get_approval_policy(tool_id, action_id)
            return StepApprovalPolicy(
                required=policy.requires_approval,
                granted=False,
                risk_level=policy.risk_level.value,
                reason=policy.policy_reason if policy.requires_approval else None,
            )
        except ToolRegistryError:
            return StepApprovalPolicy(
                required=True,
                granted=False,
                risk_level="high",
                reason="Unregistered tool/action flagged for safety review.",
            )

    @staticmethod
    def aggregate_workflow_approval(steps: list[DetailedWorkflowStep]) -> ApprovalRequirement:
        """Summarize workflow-level human approval requirements across all steps."""
        actions = [
            f"{step.tool.value}.{step.action.value}"
            for step in steps
            if step.approval_requirement.required
        ]
        deduped = list(dict.fromkeys(actions))
        if not deduped:
            return ApprovalRequirement(
                required=False,
                reason=None,
                actions_requiring_approval=[],
            )
        return ApprovalRequirement(
            required=True,
            reason=(
                "Backend policy requires explicit human approval before executing external emails, "
                "Slack notifications, spreadsheet edits, or document uploads."
            ),
            actions_requiring_approval=deduped,
        )
