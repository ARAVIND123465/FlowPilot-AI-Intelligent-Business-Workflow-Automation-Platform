from typing import TYPE_CHECKING

from app.ai.intent.intent_registry import (
    INTENT_TAXONOMY,
    IntentDefinition,
    render_intent_taxonomy,
)

if TYPE_CHECKING:
    from app.ai.intent.classifier import IntentClassifier
    from app.ai.intent.entity_extractor import EntityExtractor
    from app.ai.intent.intent_router import IntentRouter
    from app.ai.intent.validator import validate_intent_payload


def __getattr__(name: str):
    if name == "IntentClassifier":
        from app.ai.intent.classifier import IntentClassifier

        return IntentClassifier
    if name == "EntityExtractor":
        from app.ai.intent.entity_extractor import EntityExtractor

        return EntityExtractor
    if name == "IntentRouter":
        from app.ai.intent.intent_router import IntentRouter

        return IntentRouter
    if name == "validate_intent_payload":
        from app.ai.intent.validator import validate_intent_payload

        return validate_intent_payload
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "EntityExtractor",
    "INTENT_TAXONOMY",
    "IntentClassifier",
    "IntentDefinition",
    "IntentRouter",
    "render_intent_taxonomy",
    "validate_intent_payload",
]
