from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.base import LLMError
from app.ai.langchain_engine import LangChainModelFactory
from app.ai.structured_output.exceptions import StructuredOutputError
from app.ai.workflow_planner import WorkflowPlanner
from app.api.routes.llm import ensure_local_development_only
from app.schemas.workflow import (
    WorkflowPlanRequest,
    WorkflowPlanResponse,
    WorkflowValidateRequest,
    WorkflowValidateResponse,
    WorkflowVisualizeRequest,
    WorkflowVisualizeResponse,
)

router = APIRouter(
    prefix="/ai/workflows",
    tags=["AI Workflow Planning"],
    dependencies=[Depends(ensure_local_development_only)],
)


@lru_cache(maxsize=1)
def get_workflow_planner() -> WorkflowPlanner:
    """Return a cached WorkflowPlanner sharing FlowPilot's ToolRegistry and model factory."""
    return WorkflowPlanner(model_factory=LangChainModelFactory())


@router.post(
    "/plan",
    response_model=WorkflowPlanResponse,
    status_code=status.HTTP_200_OK,
    summary="Plan and validate a dependency-aware business workflow via LangGraph (Dev only)",
)
async def plan_business_workflow(
    payload: WorkflowPlanRequest,
    planner: WorkflowPlanner = Depends(get_workflow_planner),
) -> WorkflowPlanResponse:
    """Decompose instruction, resolve DAG dependencies, enforce approvals, and validate workflow."""
    try:
        return await planner.plan_via_langgraph(
            instruction=payload.instruction,
            include_visualization=payload.include_visualization,
        )
    except (LLMError, StructuredOutputError) as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@router.post(
    "/validate",
    response_model=WorkflowValidateResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate a supplied workflow draft deterministically without storing or executing it (Dev only)",
)
def validate_workflow_draft(
    payload: WorkflowValidateRequest,
    planner: WorkflowPlanner = Depends(get_workflow_planner),
) -> WorkflowValidateResponse:
    """Validate workflow structure, DAG, mappings, conditions, parameters, and approvals."""
    return planner.validate_draft(payload.draft)


@router.post(
    "/visualize",
    response_model=WorkflowVisualizeResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate safe Mermaid and React Flow visualization metadata for a workflow draft (Dev only)",
)
def visualize_workflow_draft(
    payload: WorkflowVisualizeRequest,
    planner: WorkflowPlanner = Depends(get_workflow_planner),
) -> WorkflowVisualizeResponse:
    """Return sanitized Mermaid diagram, node/edge graph, execution groups, and approval gates."""
    return planner.visualize_draft(payload.draft)
