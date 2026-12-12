from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.workflow import DetailedWorkflowPlan, WorkflowPlanDraftInput


class WorkflowCreateRequest(BaseModel):
    """Create a persistent versioned workflow from a validated plan or draft."""

    model_config = ConfigDict(extra="forbid")

    plan: DetailedWorkflowPlan | None = None
    draft: WorkflowPlanDraftInput | None = None

    @model_validator(mode="after")
    def require_one(self) -> "WorkflowCreateRequest":
        if self.plan is None and self.draft is None:
            raise ValueError("Either 'plan' or 'draft' must be supplied.")
        return self


class WorkflowDetailResponse(BaseModel):
    """Persisted workflow metadata and active immutable plan snapshot."""

    status: str = "success"
    id: str
    workflow_key: str
    name: str
    description: str
    business_objective: str
    workspace_scope: str
    latest_version_number: int
    version_id: str
    plan_digest: str
    plan: DetailedWorkflowPlan
    created_at: datetime
    updated_at: datetime


class WorkflowListItem(BaseModel):
    id: str
    workflow_key: str
    name: str
    latest_version_number: int
    created_at: datetime


class WorkflowListResponse(BaseModel):
    status: str = "success"
    total: int
    workflows: list[WorkflowListItem]


class WorkflowExecuteRequest(BaseModel):
    """Request body for POST /api/v1/workflows/{workflow_id}/execute."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["sync", "async"] = "sync"
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=120)
    input_payload: dict[str, Any] = Field(default_factory=dict)


class ExecutionSummaryResponse(BaseModel):
    """Execution status response (safe local-only metadata; external_execution_enabled always False)."""

    execution_id: str
    workflow_id: str
    workflow_version_id: str
    status: str
    execution_mode: str = "local"
    external_execution_enabled: Literal[False] = False
    celery_task_id: str | None = None
    idempotent_replay: bool = False
    output_summary: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    failure_category: str | None = None
    queue_wait_ms: float | None = None
    queued_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class StepExecutionItem(BaseModel):
    step_id: str
    step_name: str
    tool: str
    action: str
    status: str
    is_simulated: bool
    attempt_count: int
    max_attempts: int
    depends_on: list[str]
    resolved_inputs: dict[str, Any]
    output_data: dict[str, Any]
    error_message: str | None = None
    failure_category: str | None = None
    duration_ms: float | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ExecutionStepsResponse(BaseModel):
    status: str = "success"
    execution_id: str
    total_steps: int
    steps: list[StepExecutionItem]


class ExecutionEventItem(BaseModel):
    id: str
    step_id: str | None = None
    event_type: str
    from_status: str | None = None
    to_status: str | None = None
    message: str
    metadata: dict[str, Any]
    created_at: datetime


class ExecutionEventsResponse(BaseModel):
    status: str = "success"
    execution_id: str
    total_events: int
    events: list[ExecutionEventItem]
