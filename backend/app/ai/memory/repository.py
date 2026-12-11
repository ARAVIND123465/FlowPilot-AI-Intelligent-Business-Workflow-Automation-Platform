import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.ai.memory.policies import redact_secret_text, sanitize_memory_dict, sanitize_stored_text
from app.ai.memory.summarizer import estimate_tokens
from app.db.models.memory import (
    AgentMemory,
    Conversation,
    ConversationMessage,
    ConversationSummary,
)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


class MemoryRepository:
    """Repository managing conversations, messages, summaries, and agent_memory."""

    def __init__(self, db: Session | None = None) -> None:
        self._db = db
        # Isolated in-memory fallback store used only when db=None in unit tests
        self._mem_convs: dict[uuid.UUID, dict[str, Any]] = {}
        self._mem_msgs: dict[uuid.UUID, list[dict[str, Any]]] = {}
        self._mem_summaries: dict[uuid.UUID, list[dict[str, Any]]] = {}
        self._mem_entries: list[dict[str, Any]] = []

    def create_conversation(
        self,
        *,
        title: str = "New Workflow Conversation",
        workspace_scope: str = "local_dev_workspace",
        owner_label: str = "local_dev_user",
    ) -> dict[str, Any]:
        conv_id = uuid.uuid4()
        thread_id = f"thread_{conv_id.hex}"
        safe_title = sanitize_stored_text(title) or "New Workflow Conversation"

        if self._db is not None:
            row = Conversation(
                id=conv_id,
                thread_id=thread_id,
                title=safe_title[:255],
                workspace_scope=workspace_scope,
                owner_label=owner_label,
                status="active",
                short_term_state={},
                workflow_draft=None,
            )
            self._db.add(row)
            self._db.commit()
            self._db.refresh(row)
            return self._conv_to_dict(row)

        now = _now_utc()
        record = {
            "id": conv_id,
            "thread_id": thread_id,
            "title": safe_title[:255],
            "workspace_scope": workspace_scope,
            "owner_label": owner_label,
            "status": "active",
            "current_objective": None,
            "short_term_state": {},
            "workflow_draft": None,
            "created_at": now,
            "updated_at": now,
        }
        self._mem_convs[conv_id] = record
        self._mem_msgs[conv_id] = []
        self._mem_summaries[conv_id] = []
        return dict(record)

    def get_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> dict[str, Any] | None:
        if self._db is not None:
            row = (
                self._db.query(Conversation)
                .filter(
                    Conversation.id == conversation_id,
                    Conversation.workspace_scope == workspace_scope,
                    Conversation.is_deleted.is_(False),
                )
                .first()
            )
            return self._conv_to_dict(row) if row is not None else None

        rec = self._mem_convs.get(conversation_id)
        if rec and rec.get("workspace_scope") == workspace_scope:
            return dict(rec)
        return None

    def list_messages(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> list[dict[str, Any]]:
        if self.get_conversation(conversation_id, workspace_scope=workspace_scope) is None:
            return []

        if self._db is not None:
            rows = (
                self._db.query(ConversationMessage)
                .filter(ConversationMessage.conversation_id == conversation_id)
                .order_by(ConversationMessage.sequence_number.asc())
                .all()
            )
            return [self._msg_to_dict(r) for r in rows]

        return [dict(m) for m in self._mem_msgs.get(conversation_id, [])]

    def append_message(
        self,
        *,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        safe_content = redact_secret_text(content)
        safe_meta = sanitize_memory_dict(metadata or {})
        tok_est = estimate_tokens(safe_content)

        if self._db is not None:
            count = (
                self._db.query(ConversationMessage)
                .filter(ConversationMessage.conversation_id == conversation_id)
                .count()
            )
            row = ConversationMessage(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                sequence_number=count + 1,
                role=role,
                content=safe_content,
                metadata_json=safe_meta,
                token_estimate=tok_est,
            )
            self._db.add(row)
            self._db.commit()
            self._db.refresh(row)
            return self._msg_to_dict(row)

        existing = self._mem_msgs.setdefault(conversation_id, [])
        item = {
            "id": uuid.uuid4(),
            "conversation_id": conversation_id,
            "sequence_number": len(existing) + 1,
            "role": role,
            "content": safe_content,
            "metadata": safe_meta,
            "token_estimate": tok_est,
            "created_at": _now_utc(),
        }
        existing.append(item)
        return dict(item)

    def update_conversation_state(
        self,
        *,
        conversation_id: uuid.UUID,
        current_objective: str | None = None,
        short_term_state: dict[str, Any] | None = None,
        workflow_draft: dict[str, Any] | None = None,
        clear_workflow_draft: bool = False,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        safe_st = sanitize_memory_dict(short_term_state) if short_term_state is not None else None
        safe_wf = sanitize_memory_dict(workflow_draft) if workflow_draft is not None else None

        if self._db is not None:
            row = self._db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if row is None:
                return None
            if current_objective is not None:
                row.current_objective = sanitize_stored_text(current_objective)
            if safe_st is not None:
                row.short_term_state = safe_st
            if clear_workflow_draft:
                row.workflow_draft = None
            elif safe_wf is not None:
                row.workflow_draft = safe_wf
            if status is not None:
                row.status = status
            row.updated_at = _now_utc()
            self._db.commit()
            self._db.refresh(row)
            return self._conv_to_dict(row)

        rec = self._mem_convs.get(conversation_id)
        if rec is None:
            return None
        if current_objective is not None:
            rec["current_objective"] = sanitize_stored_text(current_objective)
        if safe_st is not None:
            rec["short_term_state"] = safe_st
        if clear_workflow_draft:
            rec["workflow_draft"] = None
        elif safe_wf is not None:
            rec["workflow_draft"] = safe_wf
        if status is not None:
            rec["status"] = status
        rec["updated_at"] = _now_utc()
        return dict(rec)

    def save_summary(
        self,
        *,
        conversation_id: uuid.UUID,
        summary_text: str,
        summarized_up_to_sequence: int,
        preserved_facts: dict[str, Any],
    ) -> dict[str, Any]:
        safe_txt = redact_secret_text(summary_text)
        safe_facts = sanitize_memory_dict(preserved_facts)
        if self._db is not None:
            row = ConversationSummary(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                summary_text=safe_txt,
                summarized_up_to_sequence=summarized_up_to_sequence,
                preserved_facts=safe_facts,
            )
            self._db.add(row)
            self._db.commit()
            self._db.refresh(row)
            return {
                "id": row.id,
                "summary_text": row.summary_text,
                "summarized_up_to_sequence": row.summarized_up_to_sequence,
                "preserved_facts": row.preserved_facts,
                "created_at": row.created_at,
            }

        item = {
            "id": uuid.uuid4(),
            "summary_text": safe_txt,
            "summarized_up_to_sequence": summarized_up_to_sequence,
            "preserved_facts": safe_facts,
            "created_at": _now_utc(),
        }
        self._mem_summaries.setdefault(conversation_id, []).append(item)
        return dict(item)

    def get_latest_summary(self, conversation_id: uuid.UUID) -> dict[str, Any] | None:
        if self._db is not None:
            row = (
                self._db.query(ConversationSummary)
                .filter(ConversationSummary.conversation_id == conversation_id)
                .order_by(ConversationSummary.created_at.desc())
                .first()
            )
            if row is None:
                return None
            return {
                "id": row.id,
                "summary_text": row.summary_text,
                "summarized_up_to_sequence": row.summarized_up_to_sequence,
                "preserved_facts": row.preserved_facts,
                "created_at": row.created_at,
            }

        items = self._mem_summaries.get(conversation_id, [])
        return dict(items[-1]) if items else None

    def upsert_memory(
        self,
        *,
        conversation_id: uuid.UUID | None,
        workspace_scope: str,
        memory_scope: str,
        memory_type: str,
        memory_key: str,
        memory_value: dict[str, Any],
        confirmed: bool,
    ) -> dict[str, Any]:
        safe_val = sanitize_memory_dict(memory_value)
        if self._db is not None:
            existing = (
                self._db.query(AgentMemory)
                .filter(
                    AgentMemory.workspace_scope == workspace_scope,
                    AgentMemory.memory_scope == memory_scope,
                    AgentMemory.memory_key == memory_key,
                    AgentMemory.conversation_id == conversation_id,
                )
                .first()
            )
            if existing is not None:
                existing.memory_type = memory_type
                existing.memory_value = safe_val
                existing.confirmed = confirmed
                self._db.commit()
                self._db.refresh(existing)
                return self._mem_to_dict(existing)

            row = AgentMemory(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                workspace_scope=workspace_scope,
                memory_scope=memory_scope,
                memory_type=memory_type,
                memory_key=memory_key,
                memory_value=safe_val,
                confirmed=confirmed,
            )
            self._db.add(row)
            self._db.commit()
            self._db.refresh(row)
            return self._mem_to_dict(row)

        for entry in self._mem_entries:
            if (
                entry["workspace_scope"] == workspace_scope
                and entry["memory_scope"] == memory_scope
                and entry["memory_key"] == memory_key
                and entry["conversation_id"] == conversation_id
            ):
                entry["memory_type"] = memory_type
                entry["memory_value"] = safe_val
                entry["confirmed"] = confirmed
                return dict(entry)

        rec = {
            "id": uuid.uuid4(),
            "conversation_id": conversation_id,
            "workspace_scope": workspace_scope,
            "memory_scope": memory_scope,
            "memory_type": memory_type,
            "memory_key": memory_key,
            "memory_value": safe_val,
            "confirmed": confirmed,
            "created_at": _now_utc(),
        }
        self._mem_entries.append(rec)
        return dict(rec)

    def list_long_term_memories(
        self,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> list[dict[str, Any]]:
        if self._db is not None:
            rows = (
                self._db.query(AgentMemory)
                .filter(
                    AgentMemory.workspace_scope == workspace_scope,
                    AgentMemory.memory_scope == "long_term",
                    AgentMemory.confirmed.is_(True),
                )
                .order_by(AgentMemory.updated_at.desc())
                .all()
            )
            return [self._mem_to_dict(r) for r in rows]

        return [
            dict(e)
            for e in self._mem_entries
            if e["workspace_scope"] == workspace_scope
            and e["memory_scope"] == "long_term"
            and e["confirmed"]
        ]

    def reset_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> bool:
        if self.get_conversation(conversation_id, workspace_scope=workspace_scope) is None:
            return False

        if self._db is not None:
            self._db.query(ConversationMessage).filter(
                ConversationMessage.conversation_id == conversation_id
            ).delete(synchronize_session=False)
            self._db.query(ConversationSummary).filter(
                ConversationSummary.conversation_id == conversation_id
            ).delete(synchronize_session=False)
            self._db.query(AgentMemory).filter(
                AgentMemory.conversation_id == conversation_id
            ).delete(synchronize_session=False)
            row = self._db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if row is not None:
                row.current_objective = None
                row.short_term_state = {}
                row.workflow_draft = None
                row.status = "active"
            self._db.commit()
            return True

        self._mem_msgs[conversation_id] = []
        self._mem_summaries[conversation_id] = []
        self._mem_entries = [e for e in self._mem_entries if e["conversation_id"] != conversation_id]
        self._mem_convs[conversation_id].update(
            {
                "current_objective": None,
                "short_term_state": {},
                "workflow_draft": None,
                "status": "active",
            }
        )
        return True

    def delete_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> str | None:
        conv = self.get_conversation(conversation_id, workspace_scope=workspace_scope)
        if conv is None:
            return None
        thread_id = conv["thread_id"]

        if self._db is not None:
            row = self._db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if row is not None:
                self._db.delete(row)
                self._db.commit()
            return thread_id

        self._mem_convs.pop(conversation_id, None)
        self._mem_msgs.pop(conversation_id, None)
        self._mem_summaries.pop(conversation_id, None)
        self._mem_entries = [e for e in self._mem_entries if e["conversation_id"] != conversation_id]
        return thread_id

    @staticmethod
    def _conv_to_dict(row: Conversation) -> dict[str, Any]:
        return {
            "id": row.id,
            "thread_id": row.thread_id,
            "title": row.title,
            "workspace_scope": row.workspace_scope,
            "owner_label": row.owner_label,
            "status": row.status,
            "current_objective": row.current_objective,
            "short_term_state": dict(row.short_term_state or {}),
            "workflow_draft": dict(row.workflow_draft) if row.workflow_draft is not None else None,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    @staticmethod
    def _msg_to_dict(row: ConversationMessage) -> dict[str, Any]:
        return {
            "id": row.id,
            "conversation_id": row.conversation_id,
            "sequence_number": row.sequence_number,
            "role": row.role,
            "content": row.content,
            "metadata": dict(row.metadata_json or {}),
            "token_estimate": row.token_estimate,
            "created_at": row.created_at,
        }

    @staticmethod
    def _mem_to_dict(row: AgentMemory) -> dict[str, Any]:
        return {
            "id": row.id,
            "conversation_id": row.conversation_id,
            "workspace_scope": row.workspace_scope,
            "memory_scope": row.memory_scope,
            "memory_type": row.memory_type,
            "memory_key": row.memory_key,
            "memory_value": dict(row.memory_value or {}),
            "confirmed": row.confirmed,
            "created_at": row.created_at,
        }
