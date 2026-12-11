from dataclasses import dataclass

from app.ai.base import LLMUsage
from app.ai.intent.classifier import IntentClassifier
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.discovery import ToolDiscovery
from app.schemas.intent import BusinessIntent, IntentClassificationResult
from app.schemas.tool_calling import FunctionDeclarationSchema


@dataclass(frozen=True, slots=True)
class SelectedToolsContext:
    """Relevant candidate function declarations selected for a business instruction."""

    classification: IntentClassificationResult
    declarations: list[FunctionDeclarationSchema]
    classification_usage: LLMUsage | None = None


class ToolSelector:
    """Uses IntentClassifier and ToolRegistry/ToolDiscovery to select relevant functions for Gemini."""

    def __init__(
        self,
        intent_classifier: IntentClassifier | None = None,
        tool_discovery: ToolDiscovery | None = None,
        declaration_builder: FunctionDeclarationBuilder | None = None,
    ) -> None:
        self._classifier = intent_classifier or IntentClassifier()
        self._discovery = tool_discovery or ToolDiscovery()
        self._builder = declaration_builder or FunctionDeclarationBuilder()

    async def select_for_instruction(self, instruction: str) -> SelectedToolsContext:
        """Classify intent and return relevant Gemini function declarations (never all tools blindly)."""
        classification = await self._classifier.classify(instruction=instruction)

        usage: LLMUsage | None = None
        if classification.usage is not None:
            in_t = classification.usage.input_tokens or 0
            out_t = classification.usage.output_tokens or 0
            usage = LLMUsage(
                input_tokens=in_t,
                output_tokens=out_t,
                total_tokens=in_t + out_t,
            )

        if (
            not classification.is_supported
            or classification.primary_intent in (
                BusinessIntent.UNSUPPORTED,
                BusinessIntent.GENERAL_BUSINESS_QUESTION,
            )
        ):
            return SelectedToolsContext(
                classification=classification,
                declarations=[],
                classification_usage=usage,
            )

        candidates = self._discovery.discover(
            primary_intent=classification.primary_intent,
            secondary_intents=classification.secondary_intents,
            requested_actions=[a.action for a in classification.requested_actions],
            required_integrations=[i.value for i in classification.required_integrations],
            instruction_text=instruction,
        )

        # Avoid passing unrelated external storage tools when spreadsheet/email intents are clear
        has_spreadsheet_ref = any(
            kw in instruction.lower() for kw in ("sheet", "spreadsheet", "demo-sheet")
        )
        has_drive_ref = any(kw in instruction.lower() for kw in ("drive", "folder", "upload"))
        has_report_ref = any(
            kw in instruction.lower() for kw in ("report", "summary", "summarize")
        )

        pairs: list[tuple[str, str]] = []
        for cand in candidates:
            if cand.tool_id == "google_drive" and has_spreadsheet_ref and not has_drive_ref:
                continue
            for action_id in cand.actions:
                pairs.append((cand.tool_id, action_id))

        # Ensure summary reporting is available when duplicate detection or validation is requested
        tool_ids = {t for t, _ in pairs}
        if ("data_validation" in tool_ids or has_report_ref) and "report_generator" not in tool_ids:
            pairs.append(("report_generator", "generate_summary"))
        if "google_sheets" in tool_ids and "data_validation" not in tool_ids and "order" in instruction.lower():
            pairs.append(("data_validation", "validate_records"))
            pairs.append(("data_validation", "detect_duplicates"))

        declarations = self._builder.build_for_pairs(pairs)
        return SelectedToolsContext(
            classification=classification,
            declarations=declarations,
            classification_usage=usage,
        )
