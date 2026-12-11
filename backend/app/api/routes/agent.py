from fastapi import APIRouter, Depends, status

from app.ai.agents import BusinessAgentService, get_business_agent_service
from app.api.routes.llm import ensure_local_development_only
from app.schemas.agent import (
    AgentGraphMetadataResponse,
    AgentRunRequest,
    AgentRunResponse,
)

router = APIRouter(
    prefix="/ai/agent",
    tags=["AI LangGraph Agent"],
    dependencies=[Depends(ensure_local_development_only)],
)


@router.post(
    "/run",
    response_model=AgentRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Run FlowPilot stateful LangGraph business agent in simulation mode (Dev only)",
)
async def run_business_agent(
    payload: AgentRunRequest,
    service: BusinessAgentService = Depends(get_business_agent_service),
) -> AgentRunResponse:
    """Execute the compiled LangGraph StateGraph for a single isolated business instruction."""
    return await service.run(
        instruction=payload.instruction,
        max_iterations=payload.max_iterations,
        max_tool_calls=payload.max_tool_calls,
        max_llm_calls=payload.max_llm_calls,
    )


@router.get(
    "/graph",
    response_model=AgentGraphMetadataResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect safe LangGraph nodes, conditional transitions, and Mermaid diagram (Dev only)",
)
def inspect_agent_graph(
    service: BusinessAgentService = Depends(get_business_agent_service),
) -> AgentGraphMetadataResponse:
    """Return safe structural metadata and Mermaid representation of the compiled agent graph."""
    return service.get_graph_metadata()
