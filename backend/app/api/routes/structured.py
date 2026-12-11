from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.base import LLMError
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.ai.structured_output import StructuredWorkflowGenerator
from app.api.routes.ai import get_prompt_builder
from app.api.routes.llm import ensure_local_development_only
from app.schemas.llm import LLMUsageSchema
from app.schemas.structured_output import (
    BusinessInstructionRequest,
    StructuredOutputResponse,
)

router = APIRouter(prefix="/ai", tags=["AI Structured Output"])


def get_structured_workflow_generator(
    llm_service: LLMService = Depends(get_llm_service),
    prompt_builder: PromptBuilder = Depends(get_prompt_builder),
) -> StructuredWorkflowGenerator:
    """Build a StructuredWorkflowGenerator reusing the shared LLMService and PromptBuilder."""
    return StructuredWorkflowGenerator(
        llm_service=llm_service,
        prompt_builder=prompt_builder,
    )


@router.post(
    "/structured",
    response_model=StructuredOutputResponse,
    status_code=status.HTTP_200_OK,
    summary="Convert a business instruction into a validated structured workflow plan (Dev only)",
    dependencies=[Depends(ensure_local_development_only)],
)
async def generate_structured_workflow(
    payload: BusinessInstructionRequest,
    generator: StructuredWorkflowGenerator = Depends(get_structured_workflow_generator),
) -> StructuredOutputResponse:
    """Generate, parse, validate, and enforce constraints on a structured workflow plan."""
    try:
        result = await generator.generate_workflow(
            instruction=payload.instruction,
            prompt_version=payload.prompt_version,
            max_regeneration_attempts=payload.max_regeneration_attempts,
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

    return StructuredOutputResponse(
        status="success",
        schema_version=result.workflow.schema_version,
        prompt_version=result.prompt_version,
        provider=result.provider,
        model=result.model,
        attempts=result.attempts,
        workflow=result.workflow,
        usage=usage_schema,
    )
