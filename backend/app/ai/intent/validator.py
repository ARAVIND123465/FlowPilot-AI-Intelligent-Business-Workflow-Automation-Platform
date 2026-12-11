from app.ai.intent.entity_extractor import EntityExtractor
from app.schemas.intent import (
    BusinessIntent,
    IntentClassificationPayload,
    RequestedAction,
)
from app.schemas.workflow import PlannedIntegration

SENSITIVE_INTENTS: frozenset[BusinessIntent] = frozenset(
    {
        BusinessIntent.APPROVAL_REQUEST,
        BusinessIntent.EMAIL_AUTOMATION,
        BusinessIntent.NOTIFICATION,
    }
)

SENSITIVE_INTEGRATIONS: frozenset[PlannedIntegration] = frozenset(
    {
        PlannedIntegration.GMAIL,
        PlannedIntegration.SLACK,
    }
)

SENSITIVE_ACTION_KEYWORDS: tuple[str, ...] = (
    "send",
    "email",
    "notify",
    "alert",
    "post",
    "update",
    "append",
    "upload",
    "delete",
    "refund",
)


def _is_sensitive_action(action: RequestedAction) -> bool:
    if action.requires_approval:
        return True
    lowered = action.action.lower()
    return any(keyword in lowered for keyword in SENSITIVE_ACTION_KEYWORDS)


def validate_intent_payload(
    payload: IntentClassificationPayload,
    *,
    user_instruction: str,
    entity_extractor: EntityExtractor | None = None,
) -> IntentClassificationPayload:
    """Validate intent classification output and enforce safety/approval constraints."""
    extractor = entity_extractor or EntityExtractor()

    # 1. Unsupported / destructive consistency
    if payload.primary_intent == BusinessIntent.UNSUPPORTED or not payload.is_supported:
        return payload.model_copy(
            update={
                "primary_intent": BusinessIntent.UNSUPPORTED,
                "secondary_intents": [],
                "requested_actions": [],
                "required_integrations": [],
                "data_sources": [],
                "entities": [],
                "missing_information": [],
                "clarification_questions": [],
                "is_ambiguous": False,
                "requires_clarification": False,
                "requires_approval": False,
                "is_supported": False,
                "unsupported_reason": payload.unsupported_reason
                or "The requested operation is unsupported or violates FlowPilot AI safety rules.",
            }
        )

    # 2. Deduplicate secondary_intents and exclude primary_intent
    deduped_secondary: list[BusinessIntent] = []
    for intent in payload.secondary_intents:
        if intent != payload.primary_intent and intent not in deduped_secondary:
            deduped_secondary.append(intent)

    # 3. Validate grounded entities and force verified=False
    normalized_entities = extractor.validate_and_normalize(
        payload.entities,
        user_instruction,
    )

    # 4. Enforce human approval independently of model flag
    normalized_actions: list[RequestedAction] = []
    any_sensitive_action = False
    for act in payload.requested_actions:
        sensitive = _is_sensitive_action(act)
        if sensitive:
            any_sensitive_action = True
        normalized_actions.append(
            RequestedAction(
                action=act.action.strip(),
                target=act.target.strip() if act.target else None,
                requires_approval=sensitive,
            )
        )

    requires_approval = (
        payload.requires_approval
        or payload.primary_intent in SENSITIVE_INTENTS
        or any(sec in SENSITIVE_INTENTS for sec in deduped_secondary)
        or any(integ in SENSITIVE_INTEGRATIONS for integ in payload.required_integrations)
        or any_sensitive_action
    )

    # 5. Clarifications consistency
    questions = list(
        dict.fromkeys(
            q.strip()
            for q in [
                *payload.clarification_questions,
                *(m.question for m in payload.missing_information),
            ]
            if q and q.strip()
        )
    )

    requires_clarification = (
        payload.requires_clarification
        or payload.is_ambiguous
        or bool(payload.missing_information)
        or payload.primary_intent == BusinessIntent.CLARIFICATION_REQUIRED
    )

    if requires_clarification and not questions:
        questions = [
            "Could you specify the data source, target destination, and exact business rules for this request?"
        ]

    # Deduplicate integrations and data sources
    deduped_integrations = list(dict.fromkeys(payload.required_integrations))
    deduped_sources = list(dict.fromkeys(s.strip() for s in payload.data_sources if s.strip()))

    return payload.model_copy(
        update={
            "secondary_intents": deduped_secondary,
            "requested_actions": normalized_actions,
            "required_integrations": deduped_integrations,
            "data_sources": deduped_sources,
            "entities": normalized_entities,
            "clarification_questions": questions,
            "requires_clarification": requires_clarification,
            "requires_approval": requires_approval,
        }
    )
