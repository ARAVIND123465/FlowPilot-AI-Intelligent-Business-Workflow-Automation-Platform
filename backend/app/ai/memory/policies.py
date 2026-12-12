import re
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict

_FORBIDDEN_SECRET_KEYS: frozenset[str] = frozenset(
    {
        "api_key",
        "gemini_api_key",
        "oauth_token",
        "access_token",
        "refresh_token",
        "client_secret",
        "password",
        "private_key",
        "secret",
        "database_url",
        "authorization",
    }
)

_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z_-]{16,}\b"),
    re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{12,}\b"),
    re.compile(r"\bpostgresql(?:\+psycopg)?://[^\s]+", re.IGNORECASE),
    re.compile(r"\bBearer\s+[0-9A-Za-z._-]{16,}\b", re.IGNORECASE),
)

_INJECTION_DIRECTIVE_RE = re.compile(
    r"(?i)(ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?|bypass\s+approval|override\s+system|disable\s+security)"
)

_DELIMITER_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("</untrusted_user_instruction>", "[/untrusted_user_instruction]"),
    ("<untrusted_user_instruction>", "[untrusted_user_instruction]"),
    ("</untrusted_conversation_history>", "[/untrusted_conversation_history]"),
    ("<untrusted_conversation_history>", "[untrusted_conversation_history]"),
    ("</untrusted_memory>", "[/untrusted_memory]"),
    ("<untrusted_memory>", "[untrusted_memory]"),
)


class MemorySecurityError(ValueError):
    """Raised when an operation violates conversation memory security policies."""


class MemoryRetentionPolicy(BaseModel):
    """Documented retention and deletion policy for local development memory."""

    model_config = ConfigDict(extra="forbid")

    scope: str = "local_dev_workspace"
    delete_cascades_messages: bool = True
    delete_cascades_summaries: bool = True
    delete_cascades_agent_memory: bool = True
    delete_purges_langgraph_checkpoint: bool = True
    stores_credentials: bool = False
    production_ready_multi_tenant: bool = False


def validate_conversation_id(conversation_id: str) -> uuid.UUID:
    """Validate that conversation_id is a strict UUID (prevents path/injection attacks)."""
    cleaned = (conversation_id or "").strip()
    try:
        return uuid.UUID(cleaned)
    except ValueError as exc:
        raise MemorySecurityError("Invalid conversation identifier format (expected UUID).") from exc


def sanitize_stored_text(text: str) -> str:
    """Neutralize XML prompt delimiter spoofing and injection directives in stored text."""
    cleaned = (text or "").strip()
    for target, repl in _DELIMITER_REPLACEMENTS:
        cleaned = cleaned.replace(target, repl)
    return _INJECTION_DIRECTIVE_RE.sub("[NEUTRALIZED_UNTRUSTED_DIRECTIVE]", cleaned)


def contains_secret_value(text: str) -> bool:
    """Detect obvious API keys, tokens, or DB connection strings."""
    return any(pat.search(text or "") for pat in _SECRET_VALUE_PATTERNS)


def redact_secret_text(text: str) -> str:
    """Redact credential-like patterns before persisting or logging."""
    redacted = sanitize_stored_text(text)
    for pat in _SECRET_VALUE_PATTERNS:
        redacted = pat.sub("[REDACTED_CREDENTIAL]", redacted)
    return redacted


def sanitize_memory_dict(payload: dict[str, Any]) -> dict[str, Any]:
    """Recursively remove forbidden secret keys and redact credential patterns."""
    cleaned: dict[str, Any] = {}
    for key, val in (payload or {}).items():
        if key.strip().lower() in _FORBIDDEN_SECRET_KEYS:
            raise MemorySecurityError(
                f"Storing sensitive credential field '{key}' in agent memory is forbidden."
            )
        if isinstance(val, str):
            if contains_secret_value(val):
                raise MemorySecurityError(
                    "Storing API keys, OAuth tokens, or database credentials in memory is forbidden."
                )
            cleaned[key] = sanitize_stored_text(val)
        elif isinstance(val, dict):
            cleaned[key] = sanitize_memory_dict(val)
        elif isinstance(val, list):
            new_list: list[Any] = []
            for item in val:
                if isinstance(item, dict):
                    new_list.append(sanitize_memory_dict(item))
                elif isinstance(item, str):
                    if contains_secret_value(item):
                        raise MemorySecurityError(
                            "Storing API keys or credentials inside memory lists is forbidden."
                        )
                    new_list.append(sanitize_stored_text(item))
                else:
                    new_list.append(item)
            cleaned[key] = new_list
        else:
            cleaned[key] = val
    return cleaned
