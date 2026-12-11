from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.base import LLMError
from app.ai.llm_service import LLMService, get_llm_service
from app.core.config import Settings, get_settings
from app.schemas.llm import LLMGenerateRequest, LLMGenerateResponse, LLMUsageSchema

router = APIRouter(prefix="/llm", tags=["LLM"])

ALLOWED_DEV_ENVIRONMENTS = {"development", "dev", "local", "test"}


def ensure_local_development_only(
    settings: Settings = Depends(get_settings),
) -> None:
    """Restrict the unauthenticated LLM test endpoint to local development."""
    env = settings.ENVIRONMENT.strip().lower()
    if env not in ALLOWED_DEV_ENVIRONMENTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "LLM_DEV_ONLY",
                "message": "The LLM generation test endpoint is restricted to local development until authentication is enabled.",
            },
        )


@router.post(
    "/generate",
    response_model=LLMGenerateResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate text using the configured LLM provider (Dev only)",
    dependencies=[Depends(ensure_local_development_only)],
)
async def generate_llm_response(
    payload: LLMGenerateRequest,
    llm_service: LLMService = Depends(get_llm_service),
) -> LLMGenerateResponse:
    """Generate a text response from the configured LLM provider (Gemini)."""
    try:
        result = await llm_service.generate(
            prompt=payload.prompt,
            system_instruction=payload.system_instruction,
            temperature=payload.temperature,
            max_output_tokens=payload.max_output_tokens,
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

    return LLMGenerateResponse(
        status="success",
        provider=result.provider,
        model=result.model,
        response=result.text,
        usage=usage_schema,
    )
