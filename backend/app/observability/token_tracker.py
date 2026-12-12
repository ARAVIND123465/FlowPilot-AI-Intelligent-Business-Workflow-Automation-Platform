from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models.monitoring import AIRequestMetric, ModelUsageRecord
from app.observability.cost_tracker import CostTracker
from app.observability.tracing import CorrelationTracker


class TokenAndUsageTracker:
    """Tracks provider-reported vs estimated tokens and persists safe telemetry aggregates."""

    @staticmethod
    def record_model_usage(
        db: Session,
        *,
        module_name: str,
        model_identifier: str,
        provider: str = "gemini",
        operation_type: str = "chat",
        provider_input_tokens: int | None = None,
        provider_output_tokens: int | None = None,
        estimated_input_tokens: int = 0,
        estimated_output_tokens: int = 0,
        latency_ms: float = 0.0,
        request_id: str | None = None,
        correlation_id: str | None = None,
    ) -> ModelUsageRecord:
        snap = CorrelationTracker.current()
        is_reported = provider_input_tokens is not None or provider_output_tokens is not None
        in_tok = int(provider_input_tokens if is_reported else estimated_input_tokens) or 0
        out_tok = int(provider_output_tokens if is_reported else estimated_output_tokens) or 0
        emb_tok = in_tok if operation_type == "embedding" else 0
        est = CostTracker.estimate_cost(
            model_identifier=model_identifier,
            input_tokens=0 if operation_type == "embedding" else in_tok,
            output_tokens=0 if operation_type == "embedding" else out_tok,
            embedding_tokens=emb_tok,
        )
        rec = ModelUsageRecord(
            request_id=request_id or snap.request_id,
            correlation_id=correlation_id or snap.correlation_id,
            module_name=module_name,
            provider=provider,
            model_identifier=model_identifier,
            operation_type=operation_type,
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=in_tok + out_tok,
            is_provider_reported=is_reported,
            latency_ms=round(latency_ms, 2),
            estimated_cost_usd=est.estimated_cost_usd,
            pricing_version=est.pricing_version,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    @staticmethod
    def record_request_metric(
        db: Session,
        *,
        module_name: str,
        stage: str,
        status: str,
        duration_ms: float,
        llm_calls: int = 0,
        provider_input_tokens: int = 0,
        provider_output_tokens: int = 0,
        estimated_input_tokens: int = 0,
        estimated_output_tokens: int = 0,
        embedding_tokens: int = 0,
        model_identifier: str = "gemini-2.5-flash",
        error_category: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AIRequestMetric:
        snap = CorrelationTracker.current()
        in_for_cost = provider_input_tokens or estimated_input_tokens
        out_for_cost = provider_output_tokens or estimated_output_tokens
        est = CostTracker.estimate_cost(
            model_identifier=model_identifier,
            input_tokens=in_for_cost,
            output_tokens=out_for_cost,
            embedding_tokens=embedding_tokens,
        )
        rec = AIRequestMetric(
            request_id=snap.request_id,
            correlation_id=snap.correlation_id,
            conversation_id=snap.conversation_id,
            execution_id=snap.execution_id,
            module_name=module_name,
            stage=stage,
            status=status,
            duration_ms=round(duration_ms, 2),
            llm_calls=llm_calls,
            provider_input_tokens=provider_input_tokens,
            provider_output_tokens=provider_output_tokens,
            estimated_input_tokens=estimated_input_tokens,
            estimated_output_tokens=estimated_output_tokens,
            embedding_tokens=embedding_tokens,
            estimated_cost_usd=est.estimated_cost_usd,
            error_category=error_category,
            metadata_json=metadata or {},
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    @staticmethod
    def summarize_usage(db: Session) -> dict[str, Any]:
        settings = get_settings()
        rows = list(db.execute(select(ModelUsageRecord)).scalars().all())
        by_module: dict[str, dict[str, Any]] = {}
        reported_totals = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "calls": 0}
        estimated_totals = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "calls": 0}
        total_cost = 0.0

        for r in rows:
            total_cost += float(r.estimated_cost_usd or 0.0)
            bucket = reported_totals if r.is_provider_reported else estimated_totals
            bucket["input_tokens"] += r.input_tokens
            bucket["output_tokens"] += r.output_tokens
            bucket["total_tokens"] += r.total_tokens
            bucket["calls"] += 1

            mod = by_module.setdefault(
                r.module_name,
                {"calls": 0, "input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0.0},
            )
            mod["calls"] += 1
            mod["input_tokens"] += r.input_tokens
            mod["output_tokens"] += r.output_tokens
            mod["estimated_cost_usd"] = round(mod["estimated_cost_usd"] + float(r.estimated_cost_usd or 0.0), 8)

        return {
            "total_records": len(rows),
            "provider_reported_usage": reported_totals,
            "estimated_fallback_usage": estimated_totals,
            "total_estimated_cost_usd": round(total_cost, 8),
            "pricing_effective_date": settings.PRICING_EFFECTIVE_DATE,
            "cost_disclaimer": "Estimated cost using configured reference rates; not an official provider invoice.",
            "usage_by_module": by_module,
        }

    @staticmethod
    def purge_expired_metrics(db: Session) -> int:
        days = max(1, get_settings().OBSERVABILITY_RETENTION_DAYS)
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        res1 = db.execute(delete(ModelUsageRecord).where(ModelUsageRecord.created_at < cutoff))
        res2 = db.execute(delete(AIRequestMetric).where(AIRequestMetric.created_at < cutoff))
        db.commit()
        return int((res1.rowcount or 0) + (res2.rowcount or 0))
