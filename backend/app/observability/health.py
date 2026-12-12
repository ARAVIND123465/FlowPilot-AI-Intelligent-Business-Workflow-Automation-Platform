import time
from typing import Any

import redis as redis_lib
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings


def check_system_monitoring_health(db: Session) -> dict[str, Any]:
    """Probe PostgreSQL, pgvector extension, Redis broker, and LLM config without leaking secrets."""
    settings = get_settings()

    # 1. PostgreSQL + pgvector
    db_status = "unavailable"
    pgvector_status = "unavailable"
    db_latency_ms = None
    t0 = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        db_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        db_status = "healthy"
        ext = db.execute(text("SELECT extversion FROM pg_extension WHERE extname='vector'")).scalar_one_or_none()
        if ext:
            pgvector_status = f"enabled ({ext})"
    except Exception:
        db_status = "unavailable"

    # 2. Redis broker
    redis_status = "unavailable"
    redis_latency_ms = None
    t1 = time.perf_counter()
    try:
        client = redis_lib.Redis.from_url(settings.CELERY_BROKER_URL, socket_connect_timeout=1.5, socket_timeout=1.5)
        if client.ping():
            redis_latency_ms = round((time.perf_counter() - t1) * 1000.0, 2)
            redis_status = "healthy"
        client.close()
    except Exception:
        redis_status = "unavailable"

    overall = "healthy" if db_status == "healthy" else "degraded"
    return {
        "status": overall,
        "environment": settings.ENVIRONMENT,
        "components": {
            "postgresql": {"status": db_status, "latency_ms": db_latency_ms},
            "pgvector": {"status": pgvector_status},
            "redis_broker": {"status": redis_status, "latency_ms": redis_latency_ms},
            "llm_provider": {
                "provider": settings.LLM_PROVIDER,
                "model": settings.LLM_MODEL,
                "api_key_configured": bool(settings.GEMINI_API_KEY),
            },
            "embedding_provider": {
                "provider": settings.RAG_EMBEDDING_PROVIDER,
                "model": settings.RAG_EMBEDDING_MODEL,
                "dimension": settings.RAG_EMBEDDING_DIMENSION,
            },
            "execution_engine": {
                "mode": settings.WORKFLOW_EXECUTION_MODE,
                "external_execution_enabled": settings.EXTERNAL_EXECUTION_ENABLED,
                "external_tracing_enabled": settings.EXTERNAL_TRACING_ENABLED,
            },
        },
    }
