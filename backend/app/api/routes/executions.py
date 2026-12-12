from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.llm import ensure_local_development_only
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.execution import (
    ExecutionRepository,
    ExecutionRepositoryError,
    ExecutionSecurityError,
    IdempotencyConflictError,
    RuntimeMappingError,
    WorkflowExecutionEngine,
)
from app.execution.workers.tasks import execute_workflow_task
from app.schemas.execution import (
    ExecutionEventItem,
    ExecutionEventsResponse,
    ExecutionStepsResponse,
    ExecutionSummaryResponse,
    StepExecutionItem,
    WorkflowCreateRequest,
    WorkflowDetailResponse,
    WorkflowExecuteRequest,
    WorkflowListItem,
    WorkflowListResponse,
)
from app.schemas.workflow import DetailedWorkflowPlan

workflows_router = APIRouter(
    prefix="/workflows",
    tags=["Workflow Management & Execution"],
    dependencies=[Depends(ensure_local_development_only)],
)

executions_router = APIRouter(
    prefix="/executions",
    tags=["Workflow Executions & Observability"],
    dependencies=[Depends(ensure_local_development_only)],
)


def get_execution_engine(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkflowExecutionEngine:
    return WorkflowExecutionEngine(
        repository=ExecutionRepository(db=db),
        settings=settings,
    )


def _to_exec_summary(exe: Any, *, idempotent_replay: bool = False) -> ExecutionSummaryResponse:
    return ExecutionSummaryResponse(
        execution_id=str(exe.id),
        workflow_id=str(exe.workflow_id),
        workflow_version_id=str(exe.workflow_version_id),
        status=exe.status,
        execution_mode=exe.execution_mode,
        external_execution_enabled=False,
        celery_task_id=exe.celery_task_id,
        idempotent_replay=idempotent_replay,
        output_summary=dict(exe.output_summary or {}),
        error_message=exe.error_message,
        failure_category=exe.failure_category,
        queue_wait_ms=exe.queue_wait_ms,
        queued_at=exe.queued_at,
        started_at=exe.started_at,
        completed_at=exe.completed_at,
        created_at=exe.created_at,
    )


@workflows_router.post(
    "",
    response_model=WorkflowDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a validated workflow plan with immutable versioning (Dev only)",
)
def create_workflow(
    payload: WorkflowCreateRequest,
    engine: WorkflowExecutionEngine = Depends(get_execution_engine),
) -> WorkflowDetailResponse:
    try:
        wf, ver = engine.create_workflow_from_plan(
            plan=payload.plan,
            draft=payload.draft,
        )
    except RuntimeMappingError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "WORKFLOW_DAG_INVALID", "message": str(exc)},
        ) from exc

    return WorkflowDetailResponse(
        id=str(wf.id),
        workflow_key=wf.workflow_key,
        name=wf.name,
        description=wf.description,
        business_objective=wf.business_objective,
        workspace_scope=wf.workspace_scope,
        latest_version_number=wf.latest_version_number,
        version_id=str(ver.id),
        plan_digest=ver.plan_digest,
        plan=DetailedWorkflowPlan.model_validate(ver.plan_json),
        created_at=wf.created_at,
        updated_at=wf.updated_at,
    )


@workflows_router.get(
    "",
    response_model=WorkflowListResponse,
    status_code=status.HTTP_200_OK,
    summary="List persistent workflows in workspace (Dev only)",
)
def list_workflows(db: Session = Depends(get_db)) -> WorkflowListResponse:
    wfs = ExecutionRepository(db=db).list_workflows()
    return WorkflowListResponse(
        total=len(wfs),
        workflows=[
            WorkflowListItem(
                id=str(w.id),
                workflow_key=w.workflow_key,
                name=w.name,
                latest_version_number=w.latest_version_number,
                created_at=w.created_at,
            )
            for w in wfs
        ],
    )


@workflows_router.get(
    "/{workflow_id}",
    response_model=WorkflowDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve persisted workflow & immutable plan version (Dev only)",
)
def get_workflow(workflow_id: str, db: Session = Depends(get_db)) -> WorkflowDetailResponse:
    try:
        wf, ver = ExecutionRepository(db=db).resolve_workflow(workflow_id)
    except ExecutionRepositoryError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return WorkflowDetailResponse(
        id=str(wf.id),
        workflow_key=wf.workflow_key,
        name=wf.name,
        description=wf.description,
        business_objective=wf.business_objective,
        workspace_scope=wf.workspace_scope,
        latest_version_number=wf.latest_version_number,
        version_id=str(ver.id),
        plan_digest=ver.plan_digest,
        plan=DetailedWorkflowPlan.model_validate(ver.plan_json),
        created_at=wf.created_at,
        updated_at=wf.updated_at,
    )


@workflows_router.post(
    "/{workflow_id}/execute",
    response_model=ExecutionSummaryResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Execute a workflow synchronously (local) or asynchronously via Celery+Redis (Dev only)",
)
def execute_workflow(
    workflow_id: str,
    payload: WorkflowExecuteRequest,
    engine: WorkflowExecutionEngine = Depends(get_execution_engine),
) -> ExecutionSummaryResponse:
    is_async = payload.mode == "async"
    try:
        exe, is_replay = engine.initialize_execution(
            workflow_identifier=workflow_id,
            input_payload=payload.input_payload,
            idempotency_key=payload.idempotency_key,
            queued_for_worker=is_async,
        )
    except (ExecutionRepositoryError, ExecutionSecurityError) as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    except IdempotencyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "IDEMPOTENCY_CONFLICT", "message": str(exc)},
        ) from exc
    except RuntimeMappingError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "WORKFLOW_DAG_INVALID", "message": str(exc)},
        ) from exc

    if is_replay:
        return _to_exec_summary(exe, idempotent_replay=True)

    if is_async:
        task = execute_workflow_task.delay(str(exe.id))
        exe = engine._repo.transition_execution(
            exe.id,
            to_status="queued",
            celery_task_id=task.id,
            message=f"Queued background Celery execution task '{task.id}'.",
            event_type="celery_task_queued",
            metadata={"celery_task_id": task.id},
        )
        return _to_exec_summary(exe, idempotent_replay=False)

    exe = engine.run_execution(exe.id)
    return _to_exec_summary(exe, idempotent_replay=False)


@executions_router.get(
    "/{execution_id}",
    response_model=ExecutionSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve execution status and summary (Dev only)",
)
def get_execution_status(execution_id: str, db: Session = Depends(get_db)) -> ExecutionSummaryResponse:
    try:
        exe = ExecutionRepository(db=db).get_execution(execution_id)
    except ExecutionRepositoryError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    return _to_exec_summary(exe)


@executions_router.get(
    "/{execution_id}/steps",
    response_model=ExecutionStepsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve per-step execution states, retry counts, and local outputs (Dev only)",
)
def get_execution_steps(execution_id: str, db: Session = Depends(get_db)) -> ExecutionStepsResponse:
    repo = ExecutionRepository(db=db)
    try:
        exe = repo.get_execution(execution_id)
    except ExecutionRepositoryError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    steps = repo.list_steps(exe.id)
    return ExecutionStepsResponse(
        execution_id=str(exe.id),
        total_steps=len(steps),
        steps=[
            StepExecutionItem(
                step_id=s.step_id,
                step_name=s.step_name,
                tool=s.tool,
                action=s.action,
                status=s.status,
                is_simulated=s.is_simulated,
                attempt_count=s.attempt_count,
                max_attempts=s.max_attempts,
                depends_on=list(s.depends_on or []),
                resolved_inputs=dict(s.resolved_inputs or {}),
                output_data=dict(s.output_data or {}),
                error_message=s.error_message,
                failure_category=s.failure_category,
                duration_ms=s.duration_ms,
                started_at=s.started_at,
                completed_at=s.completed_at,
            )
            for s in steps
        ],
    )


@executions_router.get(
    "/{execution_id}/events",
    response_model=ExecutionEventsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve execution audit event & state transition log (Dev only)",
)
def get_execution_events(execution_id: str, db: Session = Depends(get_db)) -> ExecutionEventsResponse:
    repo = ExecutionRepository(db=db)
    try:
        exe = repo.get_execution(execution_id)
    except ExecutionRepositoryError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    events = repo.list_events(exe.id)
    return ExecutionEventsResponse(
        execution_id=str(exe.id),
        total_events=len(events),
        events=[
            ExecutionEventItem(
                id=str(e.id),
                step_id=e.step_id,
                event_type=e.event_type,
                from_status=e.from_status,
                to_status=e.to_status,
                message=e.message,
                metadata=dict(e.metadata_json or {}),
                created_at=e.created_at,
            )
            for e in events
        ],
    )


@executions_router.post(
    "/{execution_id}/cancel",
    response_model=ExecutionSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel an active or paused workflow execution safely (Dev only)",
)
def cancel_execution(
    execution_id: str,
    engine: WorkflowExecutionEngine = Depends(get_execution_engine),
) -> ExecutionSummaryResponse:
    try:
        exe = engine.cancel_execution(execution_id)
    except ExecutionRepositoryError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    return _to_exec_summary(exe)
