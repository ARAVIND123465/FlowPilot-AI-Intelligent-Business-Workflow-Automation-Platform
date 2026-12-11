from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.tools.base import (
    ApprovalPolicySummary,
    ToolActionDefinition,
    ToolCategory,
    ToolDefinition,
    ToolImplementationStatus,
    ToolRiskLevel,
)
from app.schemas.intent import BusinessIntent


class ToolListResponse(BaseModel):
    """Response for GET /api/v1/tools."""

    status: str = "success"
    total: int
    execution_available: bool = False
    tools: list[ToolDefinition]


class ToolDetailResponse(BaseModel):
    """Response for GET /api/v1/tools/{tool_id}."""

    status: str = "success"
    execution_available: bool = False
    tool: ToolDefinition


class ToolActionsResponse(BaseModel):
    """Response for GET /api/v1/tools/{tool_id}/actions."""

    status: str = "success"
    tool_id: str
    implementation_status: ToolImplementationStatus
    execution_available: bool = False
    actions: list[ToolActionDefinition]


class CandidateToolResult(BaseModel):
    """Single candidate tool recommendation produced by ToolDiscovery."""

    model_config = ConfigDict(extra="forbid")

    tool_id: str
    tool_name: str
    category: ToolCategory
    actions: list[str]
    implementation_status: ToolImplementationStatus
    required_integration: str | None = None
    requires_approval_for_some_actions: bool = False
    match_reason: str


class ToolDiscoveryRequest(BaseModel):
    """Request payload for POST /api/v1/tools/discover."""

    model_config = ConfigDict(extra="forbid")

    instruction: str | None = Field(default=None, min_length=1, max_length=4000)
    primary_intent: BusinessIntent | None = None
    secondary_intents: list[BusinessIntent] = Field(default_factory=list)
    requested_actions: list[str] = Field(default_factory=list)
    required_integrations: list[str] = Field(default_factory=list)
    categories: list[ToolCategory] = Field(default_factory=list)


class ToolDiscoveryResponse(BaseModel):
    """Response payload for POST /api/v1/tools/discover."""

    status: str = "success"
    classified_intent: BusinessIntent | None = None
    candidate_tools: list[CandidateToolResult]
    execution_available: bool = False
    note: str = (
        "Candidate tools are registry metadata only. No external integration is connected and no tool was executed."
    )


class ToolValidationRequest(BaseModel):
    """Request payload for POST /api/v1/tools/validate."""

    model_config = ConfigDict(extra="forbid")

    tool_id: str = Field(min_length=1, max_length=64)
    action_id: str = Field(min_length=1, max_length=64)
    parameters: dict[str, Any] = Field(default_factory=dict)
    mode: Literal["executable", "suggestion"] = "executable"


class ToolValidationIssue(BaseModel):
    """Single deterministic parameter or policy validation finding."""

    model_config = ConfigDict(extra="forbid")

    code: str
    field: str | None = None
    message: str


class ToolValidationResponse(BaseModel):
    """Response payload for POST /api/v1/tools/validate."""

    status: str = "success"
    tool_id: str
    action_id: str
    mode: Literal["executable", "suggestion"]
    is_valid_schema: bool
    is_executable: bool
    can_execute_now: bool = False
    implementation_status: ToolImplementationStatus | None = None
    missing_parameters: list[str] = Field(default_factory=list)
    issues: list[ToolValidationIssue] = Field(default_factory=list)
    policy: ApprovalPolicySummary | None = None
    required_permissions: list[str] = Field(default_factory=list)
    execution_available: bool = False
    note: str = (
        "Validation checks schemas, safety rules, and approval policies without executing any action."
    )
