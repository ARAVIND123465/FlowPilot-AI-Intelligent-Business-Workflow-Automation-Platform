from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.base import LLMError
from app.ai.intent import IntentClassifier
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.api.routes.ai import get_prompt_builder
from app.api.routes.llm import ensure_local_development_only
from app.schemas.intent import (
    IntentClassificationRequest,
    IntentClassificationResult,
)

router = APIRouter(prefix="/ai", tags=["AI Intent Classification"])


def get_intent_classifier(
    llm_service: LLMService = Depends(get_llm_service),
    prompt_builder: PromptBuilder = Depends(get_prompt_builder),
) -> IntentClassifier:
    """Build an IntentClassifier reusing the shared LLMService and PromptBuilder."""
    return IntentClassifier(
        llm_service=llm_service,
        prompt_builder=prompt_builder,
    )


@router.post(
    "/intent",
    response_model=IntentClassificationResult,
    status_code=status.HTTP_200_OK,
    summary="Classify business intent, extract entities, and determine routing (Dev only)",
    dependencies=[Depends(ensure_local_development_only)],
)
async def classify_business_intent(
    payload: IntentClassificationRequest,
    classifier: IntentClassifier = Depends(get_intent_classifier),
) -> IntentClassificationResult:
    """Classify a natural-language business instruction into a typed intent and routing stage."""
    try:
        return await classifier.classify(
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
