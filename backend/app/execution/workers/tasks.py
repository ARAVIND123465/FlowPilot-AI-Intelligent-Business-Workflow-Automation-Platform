import logging

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.execution.engine import WorkflowExecutionEngine
from app.execution.repository import ExecutionRepository
from app.execution.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="flowpilot.execute_workflow",
    bind=True,
    acks_late=True,
    max_retries=2,
    default_retry_delay=3,
)
def execute_workflow_task(self, execution_id: str) -> dict[str, str]:
    """Celery background worker entrypoint running deterministic PostgreSQL-backed workflow execution."""
    settings = get_settings()
    session_factory = get_session_factory()
    with session_factory() as db:
        repo = ExecutionRepository(db=db)
        engine = WorkflowExecutionEngine(repository=repo, settings=settings)
        try:
            exe = engine.run_execution(execution_id)
            return {
                "execution_id": str(exe.id),
                "status": str(exe.status),
                "execution_mode": str(exe.execution_mode),
            }
        except Exception as exc:
            logger.error("Celery worker failed for execution_id=%s err=%s", execution_id, type(exc).__name__)
            raise
