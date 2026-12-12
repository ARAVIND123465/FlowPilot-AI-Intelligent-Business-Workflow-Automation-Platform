from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class EvaluationRunRequest(BaseModel):
    """Request body for POST /api/v1/evaluations/run."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["mocked", "live"] = "mocked"
    target_module: Literal["all", "intent", "tool_calling", "workflow", "rag", "agent", "safety"] = "all"
    live_opt_in: bool = False
    max_live_cases: int | None = Field(default=None, ge=1, le=20)
    prompt_version: str = Field(default="v1", min_length=1, max_length=64)


class EvaluationRunResponse(BaseModel):
    status: str = "success"
    run_id: str
    run_mode: str
    target_module: str
    model_identifier: str
    prompt_version: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    safety_violations: int
    quality_gates_passed: bool
    gate_report: dict[str, Any]
    summary_metrics: dict[str, Any]
    optimization_benchmarks: dict[str, Any]
    estimated_cost_usd: float
    cost_disclaimer: str
    duration_ms: float
    dataset_summary: dict[str, Any]
    production_readiness: dict[str, Any]


class EvaluationStoredResponse(BaseModel):
    status: str = "success"
    id: str
    run_mode: str
    target_module: str
    dataset_version: str
    prompt_version: str
    model_identifier: str
    run_status: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    safety_violations: int
    quality_gates_passed: bool
    gate_report: dict[str, Any]
    summary_metrics: dict[str, Any]
    estimated_cost_usd: float
    duration_ms: float
    created_at: datetime
    completed_at: datetime | None = None
