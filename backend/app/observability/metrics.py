import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.execution import WorkflowExecution
from app.db.models.monitoring import AIRequestMetric


def compute_latency_stats(samples_ms: list[float]) -> dict[str, Any]:
    """Compute sample count, avg, p50, p95, p99 latencies cleanly."""
    clean = sorted(max(0.0, float(x)) for x in samples_ms)
    n = len(clean)
    if n == 0:
        return {"count": 0, "avg_ms": 0.0, "p50_ms": None, "p95_ms": None, "p99_ms": None}

    def _pct(p: float) -> float:
        idx = max(0, min(n - 1, math.ceil((p / 100.0) * n) - 1))
        return round(clean[idx], 2)

    return {
        "count": n,
        "avg_ms": round(sum(clean) / n, 2),
        "p50_ms": _pct(50.0),
        "p95_ms": _pct(95.0) if n >= 2 else None,
        "p99_ms": _pct(99.0) if n >= 10 else None,
    }


class PerformanceMonitor:
    """Queries recorded metrics & execution queue/run timings for performance reporting."""

    @staticmethod
    def summarize_performance(db: Session) -> dict[str, Any]:
        rows = list(db.execute(select(AIRequestMetric)).scalars().all())
        by_module_samples: dict[str, list[float]] = {}
        all_samples: list[float] = []
        error_count = 0

        for r in rows:
            all_samples.append(r.duration_ms)
            by_module_samples.setdefault(r.module_name, []).append(r.duration_ms)
            if r.status not in {"ok", "success", "completed", "simulation_completed"}:
                error_count += 1

        exec_rows = list(db.execute(select(WorkflowExecution)).scalars().all())
        queue_waits: list[float] = []
        exec_durations: list[float] = []
        for exe in exec_rows:
            if exe.queue_wait_ms is not None:
                queue_waits.append(float(exe.queue_wait_ms))
            if exe.started_at and exe.completed_at:
                exec_durations.append(max(0.0, (exe.completed_at - exe.started_at).total_seconds() * 1000.0))

        return {
            "total_requests_recorded": len(rows),
            "error_count": error_count,
            "overall_latency": compute_latency_stats(all_samples),
            "latency_by_module": {k: compute_latency_stats(v) for k, v in by_module_samples.items()},
            "workflow_queue_wait": compute_latency_stats(queue_waits),
            "workflow_execution_duration": compute_latency_stats(exec_durations),
        }
