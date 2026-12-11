from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.base import LLMError
from app.ai.intent.classifier import IntentClassifier
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.ai.tool_calling import (
    FunctionDeclarationBuilder,
    ToolCallingOrchestrator,
    ToolSelector,
)
from app.api.routes.ai import get_prompt_builder
from app.api.routes.llm import ensure_local_development_only
from app.core.config import Settings, get_settings
from app.schemas.tool_calling import ToolCallingRequest, ToolCallingResponse

router = APIRouter(prefix="/ai", tags=["AI Tool Calling"])


def get_tool_calling_orchestrator(
    llm_service: LLMService = Depends(get_llm_service),
    prompt_builder: PromptBuilder = Depends(get_prompt_builder),
    settings: Settings = Depends(get_settings),
) -> ToolCallingOrchestrator:
    """Build ToolCallingOrchestrator sharing the singleton LLMService, PromptBuilder, and ToolRegistry."""
    builder = FunctionDeclarationBuilder()
    classifier = IntentClassifier(
        llm_service=llm_service,
        prompt_builder=prompt_builder,
    )
    selector = ToolSelector(
        intent_classifier=classifier,
        declaration_builder=builder,
    )
    return ToolCallingOrchestrator(
        llm_service=llm_service,
        prompt_builder=prompt_builder,
        tool_selector=selector,
        declaration_builder=builder,
        settings=settings,
    )


@router.post(
    "/tool-call",
    response_model=ToolCallingResponse,
    status_code=status.HTTP_200_OK,
    summary="Run native LLM function calling with simulated business tools (Dev only)",
    dependencies=[Depends(ensure_local_development_only)],
)
async def execute_tool_calling_simulation(
    payload: ToolCallingRequest,
    orchestrator: ToolCallingOrchestrator = Depends(get_tool_calling_orchestrator),
) -> ToolCallingResponse:
    """Select candidate tools, run native Gemini function calling, validate calls, and simulate responses."""
    try:
        return await orchestrator.run(
            instruction=payload.instruction,
            max_rounds=payload.max_rounds,
            max_calls=payload.max_calls,
        )
    except LLMError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={
                "code": exc.code,
                "message": exc.message,
            },
        ) from exc
