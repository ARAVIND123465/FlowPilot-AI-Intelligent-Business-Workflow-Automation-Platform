from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.ai.memory.long_term import LongTermMemoryType
from app.ai.memory.policies import MemoryRetentionPolicy
from app.ai.memory.short_term import ShortTermMemorySnapshot
from app.schemas.agent import AgentRunResponse
from app.schemas.workflow import DecomposedTask, DetailedWorkflowPlan, WorkflowCondition


class ConversationCreateRequest(BaseModel):
    """Request body for POST /api/v1/ai/conversations."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="New Workflow Conversation", min_length=1, max_length=255)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned or "New Workflow Conversation"


class ConversationSummaryView(BaseModel):
    """Public metadata for a single conversation."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: str
    thread_id: str
    title: str
    workspace_scope: str
    status: str
    current_objective: str | None = None
    short_term_memory: ShortTermMemorySnapshot
    workflow_draft: dict[str, Any] | None = None
    retention_policy: MemoryRetentionPolicy = Field(default_factory=MemoryRetentionPolicy)
    created_at: datetime
    updated_at: datetime


class ConversationCreateResponse(BaseModel):
    """Response for POST /api/v1/ai/conversations."""

    status: str = "success"
    conversation: ConversationSummaryView


class ConversationDetailResponse(BaseModel):
    """Response for GET /api/v1/ai/conversations/{conversation_id}."""

    status: str = "success"
    conversation: ConversationSummaryView
    latest_summary: str | None = None
    checkpointer_backend: str
    checkpoint_state: dict[str, Any] | None = None


class ConversationMessageItem(BaseModel):
    """Single message record returned in conversation history."""

    model_config = ConfigDict(extra="forbid")

    id: str
    sequence_number: int
    role: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    token_estimate: int
    created_at: datetime


class ConversationMessagesResponse(BaseModel):
    """Response for GET /api/v1/ai/conversations/{conversation_id}/messages."""

    status: str = "success"
    conversation_id: str
    total: int
    messages: list[ConversationMessageItem]


class ConversationTurnRequest(BaseModel):
    """Request body for POST /api/v1/ai/conversations/{conversation_id}/message."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(..., min_length=1, max_length=4000)

    @field_validator("instruction")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned


class ConversationTurnResponse(BaseModel):
    """Response for POST /api/v1/ai/conversations/{conversation_id}/message."""

    status: str = "success"
    conversation: ConversationSummaryView
    context_stats: dict[str, Any]
    agent_response: AgentRunResponse


class WorkflowContextUpdateRequest(BaseModel):
    """Request body to revise workflow draft steps, params, or conditions cleanly."""

    model_config = ConfigDict(extra="forbid")

    add_steps: list[DecomposedTask] = Field(default_factory=list)
    remove_step_ids: list[str] = Field(default_factory=list)
    update_parameters: dict[str, dict[str, Any]] = Field(default_factory=dict)
    revise_conditions: list[WorkflowCondition] | None = None


class WorkflowContextUpdateResponse(BaseModel):
    """Response returning updated validated workflow plan and approval invalidation flag."""

    status: str = "success"
    approvals_invalidated: bool
    workflow: DetailedWorkflowPlan


class LongTermMemoryCreateRequest(BaseModel):
    """Request body for explicitly saving confirmed non-secret long-term preferences."""

    model_config = ConfigDict(extra="forbid")

    memory_type: LongTermMemoryType
    memory_key: str = Field(min_length=1, max_length=120)
    memory_value: dict[str, Any]
    confirmed: Literal[True] = True


class ConversationDeleteResponse(BaseModel):
    """Response for DELETE /api/v1/ai/conversations/{conversation_id}."""

    status: str = "success"
    conversation_id: str
    deleted: bool = True
    retention_policy: MemoryRetentionPolicy = Field(default_factory=MemoryRetentionPolicy)
