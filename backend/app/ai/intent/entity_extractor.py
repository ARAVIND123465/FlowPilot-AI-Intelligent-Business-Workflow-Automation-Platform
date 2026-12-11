import re

from app.ai.structured_output.exceptions import StructuredOutputValidationError
from app.schemas.intent import EntityType, ExtractedEntity

_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_FILE_PATTERN = re.compile(r"\b([A-Za-z0-9_.-]+\.(?:csv|xlsx|xls|pdf))\b", re.IGNORECASE)
_SLACK_CHANNEL_PATTERN = re.compile(r"(?<!\w)(#[a-z0-9][a-z0-9_-]{1,60})", re.IGNORECASE)
_ORDER_ID_PATTERN = re.compile(r"\b(ORD-[A-Za-z0-9_-]{2,32})\b")

_SOURCE_SYNONYMS: dict[str, tuple[str, ...]] = {
    "google sheets": ("google sheets", "google sheet", "spreadsheet"),
    "google drive": ("google drive", "drive"),
    "gmail": ("gmail", "email"),
    "slack": ("slack",),
    "csv": ("csv",),
    "excel": ("excel", "xlsx", "xls"),
}


class EntityExtractor:
    """Validates LLM-extracted entities against user text and merges explicit grounded patterns."""

    @staticmethod
    def _is_value_grounded(entity: ExtractedEntity, user_instruction: str) -> bool:
        lowered_instr = user_instruction.lower()
        val_lower = entity.value.strip().lower()

        if val_lower in lowered_instr:
            return True

        if entity.type in (EntityType.DATA_SOURCE, EntityType.FILE_TYPE):
            for canonical, aliases in _SOURCE_SYNONYMS.items():
                if val_lower == canonical or val_lower in aliases:
                    return any(alias in lowered_instr for alias in aliases)

        # Business conditions or approval requirements may be paraphrased concisely
        if entity.type in (
            EntityType.BUSINESS_CONDITION,
            EntityType.APPROVAL_REQUIREMENT,
        ):
            return True

        return False

    def validate_and_normalize(
        self,
        entities: list[ExtractedEntity],
        user_instruction: str,
    ) -> list[ExtractedEntity]:
        """Reject ungrounded/invented entities and ensure verified=False on all entries."""
        normalized: list[ExtractedEntity] = []
        seen: set[tuple[EntityType, str]] = set()

        for entity in entities:
            if not self._is_value_grounded(entity, user_instruction):
                raise StructuredOutputValidationError(
                    f"Extracted entity '{entity.type.value}' was not grounded in the user instruction."
                )

            cleaned_val = entity.value.strip()
            key = (entity.type, cleaned_val.lower())
            if key in seen:
                continue
            seen.add(key)

            normalized.append(
                ExtractedEntity(
                    type=entity.type,
                    value=cleaned_val,
                    explicitly_provided=True,
                    verified=False,
                )
            )

        for detected in self.extract_explicit_entities(user_instruction):
            key = (detected.type, detected.value.lower())
            if key not in seen:
                seen.add(key)
                normalized.append(detected)

        return normalized

    @staticmethod
    def extract_explicit_entities(user_instruction: str) -> list[ExtractedEntity]:
        """Deterministically detect obvious literal entities present in user text."""
        found: list[ExtractedEntity] = []

        for email in _EMAIL_PATTERN.findall(user_instruction):
            found.append(
                ExtractedEntity(
                    type=EntityType.EMAIL_ADDRESS,
                    value=email,
                    explicitly_provided=True,
                    verified=False,
                )
            )

        for fname in _FILE_PATTERN.findall(user_instruction):
            found.append(
                ExtractedEntity(
                    type=EntityType.FILE_NAME,
                    value=fname,
                    explicitly_provided=True,
                    verified=False,
                )
            )
            ext = fname.rsplit(".", 1)[-1].upper()
            if ext in {"CSV", "XLS", "XLSX"}:
                found.append(
                    ExtractedEntity(
                        type=EntityType.FILE_TYPE,
                        value=ext,
                        explicitly_provided=True,
                        verified=False,
                    )
                )

        for channel in _SLACK_CHANNEL_PATTERN.findall(user_instruction):
            found.append(
                ExtractedEntity(
                    type=EntityType.SLACK_CHANNEL,
                    value=channel,
                    explicitly_provided=True,
                    verified=False,
                )
            )

        for order_id in _ORDER_ID_PATTERN.findall(user_instruction):
            found.append(
                ExtractedEntity(
                    type=EntityType.ORDER_ID,
                    value=order_id,
                    explicitly_provided=True,
                    verified=False,
                )
            )

        return found
