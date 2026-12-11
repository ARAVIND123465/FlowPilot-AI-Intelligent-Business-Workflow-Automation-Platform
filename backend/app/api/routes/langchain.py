from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.base import LLMError
from app.ai.langchain_engine import LangChainService, get_langchain_service
from app.ai.structured_output.exceptions import StructuredOutputError
from app.api.routes.llm import ensure_local_development_only
from app.schemas.langchain import (
    LangChainAssistRequest,
    LangChainAssistResponse,
    LangChainIntentRequest,
    LangChainIntentResponse,
    LangChainStructuredRequest,
    LangChainStructuredResponse,
    LangChainToolCallRequest,
    LangChainToolCallResponse,
)

router = APIRouter(
    prefix="/ai/langchain",
    tags=["AI LangChain Pipelines"],
    dependencies=[Depends(ensure_local_development_only)],
)


def _raise_safe_http(exc: Exception) -> None:
    if isinstance(exc, LLMError):
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    if isinstance(exc, StructuredOutputError):
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    raise exc


@router.post(
    "/assist",
    response_model=LangChainAssistResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate business workflow assistance via LangChain LCEL (Dev only)",
)
async def langchain_assist(
    payload: LangChainAssistRequest,
    service: LangChainService = Depends(get_langchain_service),
) -> LangChainAssistResponse:
    try:
        return await service.generate_response(
            instruction=payload.instruction,
            prompt_version=payload.prompt_version,
            include_examples=payload.include_examples,
        )
    except (LLMError, StructuredOutputError) as exc:
        _raise_safe_http(exc)


@router.post(
    "/intent",
    response_model=LangChainIntentResponse,
    status_code=status.HTTP_200_OK,
    summary="Classify business intent via LangChain structured output (Dev only)",
)
async def langchain_classify_intent(
    payload: LangChainIntentRequest,
    service: LangChainService = Depends(get_langchain_service),
) -> LangChainIntentResponse:
    try:
        return await service.classify_intent(
            instruction=payload.instruction,
            prompt_version=payload.prompt_version,
        )
    except (LLMError, StructuredOutputError) as exc:
        _raise_safe_http(exc)


@router.post(
    "/structured",
    response_model=LangChainStructuredResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate validated workflow JSON via LangChain with_structured_output (Dev only)",
)
async def langchain_structured_workflow(
    payload: LangChainStructuredRequest,
    service: LangChainService = Depends(get_langchain_service),
) -> LangChainStructuredResponse:
    try:
        return await service.generate_structured_workflow(
            instruction=payload.instruction,
            prompt_version=payload.prompt_version,
        )
    except (LLMError, StructuredOutputError) as exc:
        _raise_safe_http(exc)


@router.post(
    "/tool-call",
    response_model=LangChainToolCallResponse,
    status_code=status.HTTP_200_OK,
    summary="Run LangChain bind_tools simulation pipeline (Dev only)",
)
async def langchain_tool_call(
    payload: LangChainToolCallRequest,
    service: LangChainService = Depends(get_langchain_service),
) -> LangChainToolCallResponse:
    try:
        return await service.simulate_tool_calls(
            instruction=payload.instruction,
            max_rounds=payload.max_rounds,
            max_calls=payload.max_calls,
        )
    except (LLMError, StructuredOutputError) as exc:
        _raise_safe_http(exc)
