from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.base import LLMError
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.api.routes.llm import ensure_local_development_only
from app.schemas.ai import AIAssistRequest, AIAssistResponse
from app.schemas.llm import LLMUsageSchema

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@lru_cache
def get_prompt_builder() -> PromptBuilder:
    """Return a cached PromptBuilder instance backed by PromptRegistry."""
    return PromptBuilder()


@router.post(
    "/assist",
    response_model=AIAssistResponse,
    status_code=status.HTTP_200_OK,
    summary="Plan or clarify a business workflow instruction (Dev only)",
    dependencies=[Depends(ensure_local_development_only)],
)
async def assist_business_workflow(
    payload: AIAssistRequest,
    prompt_builder: PromptBuilder = Depends(get_prompt_builder),
    llm_service: LLMService = Depends(get_llm_service),
) -> AIAssistResponse:
    """Build a FlowPilot AI prompt from a user instruction and call the configured LLM."""
    try:
        built_prompt = prompt_builder.build(
            user_instruction=payload.instruction,
            prompt_version=payload.prompt_version,
            include_examples=payload.include_examples,
        )
        result = await llm_service.generate(
            prompt=built_prompt.user_prompt,
            system_instruction=built_prompt.system_instruction,
        )
    except LLMError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={
                "code": exc.code,
                "message": exc.message,
            },
        ) from exc

    usage_schema = (
        LLMUsageSchema(
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
        )
        if result.usage is not None
        else None
    )

    return AIAssistResponse(
        status="success",
        provider=result.provider,
        model=result.model,
        prompt_version=built_prompt.prompt_version,
        response=result.text,
        usage=usage_schema,
    )
