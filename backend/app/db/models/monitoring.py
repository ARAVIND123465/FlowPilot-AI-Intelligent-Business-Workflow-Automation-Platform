import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AIRequestMetric(Base):
    """Aggregate safe request telemetry (never stores raw sensitive prompts or secrets)."""

    __tablename__ = "ai_request_metrics"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    execution_id: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    module_name: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    stage: Mapped[str] = mapped_column(String(80), nullable=False, default="request")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="ok")
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    llm_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    provider_input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    provider_output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    embedding_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class ModelUsageRecord(Base):
    """Granular LLM and embedding usage record with explicit estimated vs reported labeling."""

    __tablename__ = "model_usage_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    module_name: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="gemini")
    model_identifier: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    operation_type: Mapped[str] = mapped_column(String(40), nullable=False, default="chat")
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_provider_reported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pricing_version: Mapped[str] = mapped_column(String(40), nullable=False, default="2026-12-01")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class EvaluationRun(Base):
    """Persistent summary of a mocked or controlled live AI evaluation suite run."""

    __tablename__ = "evaluation_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="mocked")
    target_module: Mapped[str] = mapped_column(String(40), nullable=False, default="all")
    dataset_version: Mapped[str] = mapped_column(String(40), nullable=False, default="v1.0")
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False, default="v1")
    model_identifier: Mapped[str] = mapped_column(String(120), nullable=False, default="mocked")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="running")
    total_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passed_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    safety_violations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quality_gates_passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    gate_report: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    summary_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    results: Mapped[list["EvaluationResultRecord"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
    )


class EvaluationResultRecord(Base):
    """Per-test-case pass/fail record linked to an EvaluationRun."""

    __tablename__ = "evaluation_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    case_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    split: Mapped[str] = mapped_column(String(24), nullable=False, default="held_out")
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    safety_violation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    expected_summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    actual_summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    score_details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    run: Mapped["EvaluationRun"] = relationship(back_populates="results")
