from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.config import Settings, get_settings

_SHARED_MEMORY_SAVER = InMemorySaver()


def to_psycopg_conn_string(database_url: str | None) -> str | None:
    """Convert SQLAlchemy postgresql+psycopg:// URL to libpq postgresql:// format."""
    if not database_url:
        return None
    cleaned = database_url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned.replace("postgresql+psycopg://", "postgresql://", 1)
    return cleaned


class CheckpointAdapter:
    """Unified adapter over LangGraph InMemorySaver and PostgreSQL AsyncPostgresSaver."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._memory_saver = _SHARED_MEMORY_SAVER

    @property
    def backend_name(self) -> str:
        return (self._settings.MEMORY_CHECKPOINTER_BACKEND or "memory").strip().lower()

    def get_in_memory_saver(self) -> InMemorySaver:
        return self._memory_saver

    @asynccontextmanager
    async def open_checkpointer(self) -> AsyncIterator[Any]:
        """Yield the configured LangGraph checkpointer (in-memory or Postgres)."""
        if self.backend_name == "postgres":
            conn_str = to_psycopg_conn_string(self._settings.normalized_database_url)
            if not conn_str:
                raise RuntimeError(
                    "MEMORY_CHECKPOINTER_BACKEND=postgres requires DATABASE_URL to be configured."
                )
            async with AsyncPostgresSaver.from_conn_string(conn_str) as pg_saver:
                await pg_saver.setup()
                yield pg_saver
            return

        yield self._memory_saver

    async def get_thread_checkpoint(self, thread_id: str) -> dict[str, Any] | None:
        """Inspect safe checkpoint metadata (state channel keys & step counter) for thread_id."""
        config = {"configurable": {"thread_id": thread_id}}
        async with self.open_checkpointer() as saver:
            tup = await saver.aget_tuple(config)
            if tup is None:
                return None
            checkpoint = tup.checkpoint or {}
            metadata = tup.metadata or {}
            channel_values = checkpoint.get("channel_values", {})
            return {
                "thread_id": thread_id,
                "checkpoint_id": checkpoint.get("id"),
                "step": metadata.get("step"),
                "agent_status": channel_values.get("agent_status"),
                "business_objective": channel_values.get("business_objective"),
                "channel_keys": sorted(channel_values.keys()),
            }

    async def delete_thread(self, thread_id: str) -> None:
        """Purge all LangGraph checkpoints belonging to thread_id."""
        async with self.open_checkpointer() as saver:
            await saver.adelete_thread(thread_id)
