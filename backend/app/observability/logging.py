import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from app.core.config import get_settings

_SECRET_REDACTION_RE = re.compile(
    r"(AIza[0-9A-Za-z_-]{20,}|ya29\.[0-9A-Za-z._-]+|sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|xox[baprs]-[A-Za-z0-9-]+|postgresql(?:\+\w+)?://[^\s]+)"
)


def scrub_sensitive_value(value: str | None) -> str | None:
    """Redact API keys, OAuth tokens, and database connection URLs before logging."""
    if value is None:
        return None
    return _SECRET_REDACTION_RE.sub("[REDACTED]", value)


class SafeJSONFormatter(logging.Formatter):
    """Formats structured JSON telemetry records without exposing credentials or raw prompts."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": scrub_sensitive_value(record.getMessage()),
        }
        extra_fields = getattr(record, "structured_fields", None)
        if isinstance(extra_fields, dict):
            for k, v in extra_fields.items():
                payload[k] = scrub_sensitive_value(v) if isinstance(v, str) else v
        return json.dumps(payload, default=str)


def get_structured_logger(name: str = "flowpilot.ai") -> logging.Logger:
    settings = get_settings()
    logger = logging.getLogger(name)
    level = getattr(logging, (settings.OBSERVABILITY_LOG_LEVEL or "INFO").upper(), logging.INFO)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(SafeJSONFormatter())
        logger.addHandler(handler)
        logger.propagate = False
    return logger


def log_ai_event(
    *,
    module_name: str,
    stage: str,
    status: str,
    duration_ms: float = 0.0,
    request_id: str | None = None,
    correlation_id: str | None = None,
    conversation_id: str | None = None,
    execution_id: str | None = None,
    error_category: str | None = None,
    token_usage: dict[str, Any] | None = None,
) -> None:
    """Emit a safe structured JSON observability log entry."""
    logger = get_structured_logger("flowpilot.ai")
    logger.info(
        f"{module_name}.{stage} status={status}",
        extra={
            "structured_fields": {
                "request_id": request_id,
                "correlation_id": correlation_id,
                "conversation_id": conversation_id,
                "execution_id": execution_id,
                "module_name": module_name,
                "processing_stage": stage,
                "status": status,
                "duration_ms": round(duration_ms, 2),
                "error_category": error_category,
                "token_usage": token_usage or {},
            }
        },
    )
