import contextvars
import uuid
from dataclasses import dataclass

from app.core.config import get_settings

_correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="")
_request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="")
_conversation_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("conversation_id", default=None)
_execution_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("execution_id", default=None)


@dataclass(frozen=True)
class TraceContextSnapshot:
    correlation_id: str
    request_id: str
    conversation_id: str | None = None
    execution_id: str | None = None
    external_tracing_enabled: bool = False


class CorrelationTracker:
    """Local contextvars-based correlation tracker across FastAPI, LangGraph, and Celery."""

    @staticmethod
    def start_context(
        *,
        correlation_id: str | None = None,
        request_id: str | None = None,
        conversation_id: str | None = None,
        execution_id: str | None = None,
    ) -> TraceContextSnapshot:
        cid = (correlation_id or "").strip() or f"corr_{uuid.uuid4().hex[:12]}"
        rid = (request_id or "").strip() or f"req_{uuid.uuid4().hex[:12]}"
        _correlation_id_var.set(cid)
        _request_id_var.set(rid)
        if conversation_id is not None:
            _conversation_id_var.set(conversation_id)
        if execution_id is not None:
            _execution_id_var.set(execution_id)

        settings = get_settings()
        return TraceContextSnapshot(
            correlation_id=cid,
            request_id=rid,
            conversation_id=_conversation_id_var.get(),
            execution_id=_execution_id_var.get(),
            external_tracing_enabled=bool(settings.EXTERNAL_TRACING_ENABLED),
        )

    @staticmethod
    def bind_conversation(conversation_id: str | None) -> None:
        _conversation_id_var.set(conversation_id)

    @staticmethod
    def bind_execution(execution_id: str | None) -> None:
        _execution_id_var.set(execution_id)

    @staticmethod
    def current() -> TraceContextSnapshot:
        settings = get_settings()
        return TraceContextSnapshot(
            correlation_id=_correlation_id_var.get() or f"corr_{uuid.uuid4().hex[:12]}",
            request_id=_request_id_var.get() or f"req_{uuid.uuid4().hex[:12]}",
            conversation_id=_conversation_id_var.get(),
            execution_id=_execution_id_var.get(),
            external_tracing_enabled=bool(settings.EXTERNAL_TRACING_ENABLED),
        )

    @staticmethod
    def clear() -> None:
        _correlation_id_var.set("")
        _request_id_var.set("")
        _conversation_id_var.set(None)
        _execution_id_var.set(None)
