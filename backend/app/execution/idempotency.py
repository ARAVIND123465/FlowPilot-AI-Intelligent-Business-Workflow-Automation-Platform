import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.execution import IdempotencyRecord
from app.execution.policies import canonical_digest


class IdempotencyConflictError(Exception):
    """Raised when the same idempotency key is reused with a different request payload."""


class IdempotencyManager:
    """DB-backed idempotency manager protecting executions and individual step dispatches."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def claim_key(
        self,
        *,
        scope_type: str,
        idempotency_key: str,
        payload_for_digest: Any,
        workspace_scope: str = "local_dev_workspace",
        execution_id: uuid.UUID | None = None,
    ) -> tuple[bool, IdempotencyRecord]:
        """Attempt to claim an idempotency key; returns (is_new_claim, record)."""
        digest = canonical_digest(payload_for_digest)
        existing = self._db.execute(
            select(IdempotencyRecord).where(
                IdempotencyRecord.workspace_scope == workspace_scope,
                IdempotencyRecord.scope_type == scope_type,
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
        ).scalar_one_or_none()

        if existing is not None:
            if existing.request_digest != digest:
                raise IdempotencyConflictError(
                    f"Idempotency key '{idempotency_key}' was already used for a different payload."
                )
            return False, existing

        rec = IdempotencyRecord(
            workspace_scope=workspace_scope,
            scope_type=scope_type,
            idempotency_key=idempotency_key,
            execution_id=execution_id,
            request_digest=digest,
            status="in_progress",
            response_snapshot={},
        )
        self._db.add(rec)
        try:
            self._db.commit()
            self._db.refresh(rec)
            return True, rec
        except IntegrityError:
            self._db.rollback()
            concurrent = self._db.execute(
                select(IdempotencyRecord).where(
                    IdempotencyRecord.workspace_scope == workspace_scope,
                    IdempotencyRecord.scope_type == scope_type,
                    IdempotencyRecord.idempotency_key == idempotency_key,
                )
            ).scalar_one()
            if concurrent.request_digest != digest:
                raise IdempotencyConflictError(
                    f"Idempotency key '{idempotency_key}' conflicts with concurrent request."
                )
            return False, concurrent

    def complete_key(
        self,
        *,
        record_id: uuid.UUID,
        execution_id: uuid.UUID | None,
        status: str,
        response_snapshot: dict[str, Any],
    ) -> None:
        rec = self._db.get(IdempotencyRecord, record_id)
        if rec is None:
            return
        if execution_id is not None:
            rec.execution_id = execution_id
        rec.status = status
        rec.response_snapshot = response_snapshot
        self._db.commit()
