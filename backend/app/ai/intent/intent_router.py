from app.schemas.intent import (
    BusinessIntent,
    IntentClassificationPayload,
    IntentRoutingResult,
    RoutingDestination,
)


class IntentRouter:
    """Deterministic router mapping validated intent classifications to next processing stages."""

    @staticmethod
    def route(classification: IntentClassificationPayload) -> IntentRoutingResult:
        """Determine the next processing stage purely from validated classification metadata."""
        if (
            not classification.is_supported
            or classification.primary_intent == BusinessIntent.UNSUPPORTED
        ):
            return IntentRoutingResult(
                next_stage=RoutingDestination.UNSUPPORTED_REQUEST,
                routing_reason=classification.unsupported_reason
                or "Request involves an unsupported or unsafe operation.",
                can_proceed_to_planning=False,
                requires_clarification=False,
                requires_approval=False,
            )

        if (
            classification.requires_clarification
            or classification.is_ambiguous
            or bool(classification.missing_information)
            or classification.primary_intent == BusinessIntent.CLARIFICATION_REQUIRED
        ):
            return IntentRoutingResult(
                next_stage=RoutingDestination.CLARIFICATION,
                routing_reason="Additional business details or missing parameters are required before workflow planning.",
                can_proceed_to_planning=False,
                requires_clarification=True,
                requires_approval=classification.requires_approval,
            )

        if classification.primary_intent == BusinessIntent.GENERAL_BUSINESS_QUESTION:
            return IntentRoutingResult(
                next_stage=RoutingDestination.BUSINESS_ASSISTANCE,
                routing_reason="Informational business question routed to general AI assistance.",
                can_proceed_to_planning=False,
                requires_clarification=False,
                requires_approval=False,
            )

        return IntentRoutingResult(
            next_stage=RoutingDestination.WORKFLOW_PLANNING,
            routing_reason="Supported business instruction with sufficient details ready for workflow planning.",
            can_proceed_to_planning=True,
            requires_clarification=False,
            requires_approval=classification.requires_approval,
        )
