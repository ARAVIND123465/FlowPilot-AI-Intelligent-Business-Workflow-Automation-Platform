import time
from typing import Any


def make_trace(
    *,
    node: str,
    started_at: float,
    stage: str,
    status: str,
    transition: str,
) -> dict[str, Any]:
    """Build standard observability trace and transition update dicts."""
    duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
    return {
        "node_traces": [
            {
                "node": node,
                "duration_ms": duration_ms,
                "stage": stage,
                "status": status,
            }
        ],
        "state_transitions": [transition],
    }
