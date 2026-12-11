from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.memory.policies import MemorySecurityError, sanitize_memory_dict


class LongTermMemoryType(str, Enum):
    """Explicit non-secret long-term business memory categories (no vector DB)."""

    PREFERENCE = "preference"
    WORKFLOW_CONFIG = "workflow_config"
    CONFIRMED_RULE = "confirmed_rule"
    INTEGRATION_REFERENCE = "integration_reference"
    WORKFLOW_CONTEXT = "workflow_context"


class LongTermMemoryRecord(BaseModel):
    """Explicitly confirmed workspace-scoped long-term business memory entry."""

    model_config = ConfigDict(extra="forbid")

    memory_type: LongTermMemoryType
    memory_key: str = Field(min_length=1, max_length=120)
    memory_value: dict[str, Any]
    confirmed: bool = True
    workspace_scope: str = "local_dev_workspace"


class LongTermMemoryManager:
    """Validates and normalizes long-term business memory entries before persistence."""

    @staticmethod
    def validate_entry(
        *,
        memory_type: LongTermMemoryType,
        memory_key: str,
        memory_value: dict[str, Any],
        confirmed: bool,
        workspace_scope: str = "local_dev_workspace",
    ) -> LongTermMemoryRecord:
        if not confirmed:
            raise MemorySecurityError(
                "Only explicitly provided or user-confirmed entries may be persisted to long-term memory."
            )
        safe_value = sanitize_memory_dict(memory_value)
        return LongTermMemoryRecord(
            memory_type=memory_type,
            memory_key=memory_key.strip(),
            memory_value=safe_value,
            confirmed=True,
            workspace_scope=workspace_scope,
        )
