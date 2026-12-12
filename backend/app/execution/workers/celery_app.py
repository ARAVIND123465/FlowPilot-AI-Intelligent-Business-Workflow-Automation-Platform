from celery import Celery
from celery.signals import worker_ready, worker_shutting_down

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "flowpilot_execution",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.execution.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    worker_concurrency=max(1, settings.WORKFLOW_MAX_CONCURRENCY),
    broker_connection_retry_on_startup=True,
    task_track_started=True,
)


@worker_ready.connect
def _recover_on_worker_ready(**kwargs) -> None:
    """Safely detect and halt any stale interrupted runs when a worker starts up."""
    from app.execution.repository import ExecutionRepository
    from app.db.session import get_session_factory

    with get_session_factory()() as db:
        repo = ExecutionRepository(db=db)
        repo.recover_stale_executions(stale_after_seconds=300)


@worker_shutting_down.connect
def _on_worker_shutdown(**kwargs) -> None:
    """Graceful shutdown hook: late-acked in-flight tasks remain safe for PostgreSQL state inspection."""
    pass
