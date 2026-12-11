import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.memory.policies import redact_secret_text, sanitize_memory_dict

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CHANNEL_RE = re.compile(r"(#[a-z0-9][a-z0-9_-]{1,60})", re.IGNORECASE)
_FILE_RE = re.compile(r"\b([A-Za-z0-9_.-]+\.(?:csv|xlsx|xls))\b", re.IGNORECASE)


class ShortTermMemorySnapshot(BaseModel):
    """Conversation-scoped short-term working memory."""

    model_config = ConfigDict(extra="forbid")

    current_objective: str | None = None
    extracted_entities: list[dict[str, Any]] = Field(default_factory=list)
    confirmed_parameters: dict[str, Any] = Field(default_factory=dict)
    selected_tools: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    pending_clarifications: list[str] = Field(default_factory=list)
    clarification_responses: dict[str, str] = Field(default_factory=dict)
    simulated_tool_results: list[dict[str, Any]] = Field(default_factory=list)
    workflow_draft: dict[str, Any] | None = None


class ShortTermMemoryStore:
    """Deterministic helpers to merge multi-turn clarification & agent state safely."""

    @staticmethod
    def merge_clarification_answer(
        snapshot: ShortTermMemorySnapshot,
        user_message: str,
    ) -> tuple[ShortTermMemorySnapshot, dict[str, str]]:
        """Detect direct answers to pending missing_information fields and merge cleanly."""
        cleaned = redact_secret_text(user_message).strip()
        if not cleaned or not snapshot.missing_information:
            return snapshot, {}

        confirmed = dict(snapshot.confirmed_parameters)
        clarif_responses = dict(snapshot.clarification_responses)
        remaining_missing = list(snapshot.missing_information)
        resolved: dict[str, str] = {}

        # Extract obvious explicit formats first
        email_match = _EMAIL_RE.search(cleaned)
        if email_match and "recipient" in remaining_missing:
            confirmed["recipient"] = email_match.group(0)
            clarif_responses["recipient"] = email_match.group(0)
            resolved["recipient"] = email_match.group(0)
            remaining_missing.remove("recipient")

        channel_match = _CHANNEL_RE.search(cleaned)
        if channel_match and any(k in remaining_missing for k in ("channel_id", "slack_channel")):
            key = "channel_id" if "channel_id" in remaining_missing else "slack_channel"
            confirmed[key] = channel_match.group(1)
            clarif_responses[key] = channel_match.group(1)
            resolved[key] = channel_match.group(1)
            remaining_missing.remove(key)

        file_match = _FILE_RE.search(cleaned)
        if file_match and "file_reference" in remaining_missing:
            confirmed["file_reference"] = file_match.group(1)
            clarif_responses["file_reference"] = file_match.group(1)
            resolved["file_reference"] = file_match.group(1)
            remaining_missing.remove("file_reference")

        # Short focused reply (<= 10 words, not a brand-new unrelated command): assign to top missing field
        words = cleaned.split()
        is_new_command = any(
            cleaned.lower().startswith(verb)
            for verb in ("also ", "instead ", "create ", "delete ", "build ", "add step", "remove step")
        )
        if remaining_missing and not resolved and len(words) <= 10 and not is_new_command:
            target_field = remaining_missing.pop(0)
            value = cleaned.rstrip(".")
            confirmed[target_field] = value
            clarif_responses[target_field] = value
            resolved[target_field] = value

        next_pending = list(snapshot.pending_clarifications)
        if resolved and next_pending:
            next_pending = next_pending[len(resolved):]

        updated = snapshot.model_copy(
            update={
                "confirmed_parameters": sanitize_memory_dict(confirmed),
                "clarification_responses": sanitize_memory_dict(clarif_responses),
                "missing_information": remaining_missing,
                "pending_clarifications": next_pending,
            }
        )
        return updated, resolved

    @staticmethod
    def merge_agent_outcome(
        snapshot: ShortTermMemorySnapshot,
        *,
        business_objective: str | None,
        selected_tools: list[str],
        missing_information: list[str],
        clarification_questions: list[str],
        simulated_results: list[dict[str, Any]],
    ) -> ShortTermMemorySnapshot:
        """Update short-term memory after an agent turn while preserving confirmed details."""
        merged_tools = list(dict.fromkeys([*snapshot.selected_tools, *selected_tools]))
        merged_sim = [*snapshot.simulated_tool_results, *simulated_results][-10:]

        # Remove fields that are already confirmed
        confirmed_keys = set(snapshot.confirmed_parameters.keys())
        filtered_missing = [m for m in missing_information if m not in confirmed_keys]

        return snapshot.model_copy(
            update={
                "current_objective": business_objective or snapshot.current_objective,
                "selected_tools": merged_tools,
                "missing_information": filtered_missing,
                "pending_clarifications": list(clarification_questions) if filtered_missing else [],
                "simulated_tool_results": merged_sim,
            }
        )
