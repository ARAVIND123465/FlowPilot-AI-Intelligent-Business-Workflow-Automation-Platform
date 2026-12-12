import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.evaluation import (
    EvaluationRunner,
    build_production_readiness_review,
    generate_markdown_report,
    get_dataset_summary,
)
from app.api.routes.llm import ensure_local_development_only
from app.core.config import Settings, get_settings
from app.db.models.monitoring import EvaluationResultRecord, EvaluationRun
from app.db.session import get_db
from app.observability import (
    PerformanceMonitor,
    TokenAndUsageTracker,
    check_system_monitoring_health,
)
from app.schemas.monitoring import (
    EvaluationRunRequest,
    EvaluationRunResponse,
    EvaluationStoredResponse,
)

monitoring_router = APIRouter(
    prefix="/monitoring",
    tags=["AI Observability & Monitoring"],
    dependencies=[Depends(ensure_local_development_only)],
)

evaluations_router = APIRouter(
    prefix="/evaluations",
    tags=["AI Evaluation & Quality Gates"],
    dependencies=[Depends(ensure_local_development_only)],
)


@monitoring_router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="Deep infrastructure & AI config readiness check (Dev only)",
)
def get_monitoring_health(db: Session = Depends(get_db)) -> dict[str, Any]:
    return check_system_monitoring_health(db)


@monitoring_router.get(
    "/metrics",
    status_code=status.HTTP_200_OK,
    summary="Combined evaluation, performance, usage & production readiness metrics (Dev only)",
)
def get_monitoring_metrics(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "status": "ok",
        "dataset": get_dataset_summary(),
        "performance": PerformanceMonitor.summarize_performance(db),
        "usage": TokenAndUsageTracker.summarize_usage(db),
        "production_readiness": build_production_readiness_review(),
    }


@monitoring_router.get(
    "/usage",
    status_code=status.HTTP_200_OK,
    summary="Token usage (reported vs estimated) & estimated cost summary (Dev only)",
)
def get_monitoring_usage(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"status": "ok", **TokenAndUsageTracker.summarize_usage(db)}


@monitoring_router.get(
    "/performance",
    status_code=status.HTTP_200_OK,
    summary="Latency distribution (avg, p50, p95, p99) across AI modules and execution (Dev only)",
)
def get_monitoring_performance(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"status": "ok", **PerformanceMonitor.summarize_performance(db)}


@evaluations_router.post(
    "/run",
    response_model=EvaluationRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run mocked (default) or capped live Gemini AI evaluation suite (Dev only)",
)
async def trigger_evaluation_run(
    payload: EvaluationRunRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EvaluationRunResponse:
    if payload.mode == "live" and not payload.live_opt_in:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "LIVE_OPT_IN_REQUIRED",
                "message": "Set live_opt_in=true explicitly to run capped live Gemini evaluations.",
            },
        )

    runner = EvaluationRunner(settings=settings)
    res = await runner.run_suite(
        db=db,
        mode=payload.mode,
        target_module=payload.target_module,
        live_opt_in=payload.live_opt_in,
        max_live_cases=payload.max_live_cases,
        prompt_version=payload.prompt_version,
    )
    return EvaluationRunResponse(**{k: v for k, v in res.items() if k != "markdown_report"})


@evaluations_router.get(
    "/{evaluation_id}",
    response_model=EvaluationStoredResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve persisted EvaluationRun status and summary metrics (Dev only)",
)
def get_evaluation_run(evaluation_id: str, db: Session = Depends(get_db)) -> EvaluationStoredResponse:
    try:
        run_uuid = uuid.UUID(evaluation_id.strip())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "INVALID_ID", "message": "Invalid evaluation UUID."}) from exc

    row = db.get(EvaluationRun, run_uuid)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Evaluation run not found."})

    return EvaluationStoredResponse(
        id=str(row.id),
        run_mode=row.run_mode,
        target_module=row.target_module,
        dataset_version=row.dataset_version,
        prompt_version=row.prompt_version,
        model_identifier=row.model_identifier,
        run_status=row.status,
        total_cases=row.total_cases,
        passed_cases=row.passed_cases,
        failed_cases=row.failed_cases,
        safety_violations=row.safety_violations,
        quality_gates_passed=row.quality_gates_passed,
        gate_report=dict(row.gate_report or {}),
        summary_metrics=dict(row.summary_metrics or {}),
        estimated_cost_usd=row.estimated_cost_usd,
        duration_ms=row.duration_ms,
        created_at=row.created_at,
        completed_at=row.completed_at,
    )


@evaluations_router.get(
    "/{evaluation_id}/report",
    status_code=status.HTTP_200_OK,
    summary="Generate Markdown & case-level failure breakdown report for an EvaluationRun (Dev only)",
)
def get_evaluation_report(evaluation_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        run_uuid = uuid.UUID(evaluation_id.strip())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "INVALID_ID", "message": "Invalid evaluation UUID."}) from exc

    row = db.get(EvaluationRun, run_uuid)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Evaluation run not found."})

    results = list(
        db.execute(
            select(EvaluationResultRecord).where(EvaluationResultRecord.evaluation_run_id == row.id)
        )
        .scalars()
        .all()
    )
    failed = [
        {"case_id": r.case_id, "category": r.category, "split": r.split, "error": r.error_message}
        for r in results
        if not r.passed
    ]
    summary_dict = {
        "run_id": str(row.id),
        "run_mode": row.run_mode,
        "target_module": row.target_module,
        "model_identifier": row.model_identifier,
        "passed_cases": row.passed_cases,
        "total_cases": row.total_cases,
        "safety_violations": row.safety_violations,
        "quality_gates_passed": row.quality_gates_passed,
        "estimated_cost_usd": row.estimated_cost_usd,
        "gate_report": row.gate_report,
    }
    return {
        "status": "success",
        "evaluation_id": str(row.id),
        "markdown_report": generate_markdown_report(summary_dict),
        "failed_cases": failed,
        "production_readiness": build_production_readiness_review(),
    }
