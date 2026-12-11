import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.db.models.rag import (
    DocumentChunk,
    DocumentEmbedding,
    IngestionJob,
    KnowledgeBase,
    KnowledgeDocument,
)

_EXACT_ID_TOKEN_RE = re.compile(r"\b[A-Z]{2,8}-\d{2,10}\b")


class RAGStoreError(Exception):
    """Domain/repository error for knowledge base storage and lookup operations."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass
class RawRetrievedMatch:
    """Single candidate chunk returned by semantic or full-text PostgreSQL query."""

    chunk_id: str
    document_id: str
    knowledge_base_id: str
    document_title: str
    filename: str
    file_type: str
    chunk_index: int
    content: str
    token_estimate: int
    page_number: int | None
    section_heading: str | None
    row_reference: str | None
    chunk_metadata: dict[str, Any]
    source_metadata: dict[str, Any]
    cosine_similarity: float | None = None
    fts_score: float | None = None
    exact_id_match: bool = False


class PGVectorStore:
    """PostgreSQL + pgvector persistence and exact vector / FTS retrieval store."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_knowledge_base(
        self,
        *,
        slug: str,
        name: str,
        description: str,
        embedding_model: str,
        embedding_dimension: int,
        workspace_scope: str = "local_dev_workspace",
        owner_label: str = "local_dev_user",
    ) -> KnowledgeBase:
        clean_slug = slug.strip().lower()
        existing = self._db.execute(
            select(KnowledgeBase).where(KnowledgeBase.slug == clean_slug)
        ).scalar_one_or_none()
        if existing is not None:
            if existing.workspace_scope != workspace_scope:
                raise RAGStoreError(
                    "KNOWLEDGE_BASE_CONFLICT",
                    "A knowledge base with that identifier already exists in another workspace.",
                    status_code=409,
                )
            raise RAGStoreError(
                "KNOWLEDGE_BASE_EXISTS",
                f"Knowledge base '{clean_slug}' already exists.",
                status_code=409,
            )

        kb = KnowledgeBase(
            slug=clean_slug,
            name=name.strip(),
            description=description.strip(),
            workspace_scope=workspace_scope,
            owner_label=owner_label,
            embedding_model=embedding_model,
            embedding_dimension=embedding_dimension,
        )
        self._db.add(kb)
        self._db.commit()
        self._db.refresh(kb)
        return kb

    def list_knowledge_bases(self, *, workspace_scope: str = "local_dev_workspace") -> list[KnowledgeBase]:
        stmt = (
            select(KnowledgeBase)
            .where(
                KnowledgeBase.workspace_scope == workspace_scope,
                KnowledgeBase.is_active.is_(True),
            )
            .order_by(KnowledgeBase.created_at.desc())
        )
        return list(self._db.execute(stmt).scalars().all())

    def resolve_knowledge_base(
        self,
        kb_identifier: str,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> KnowledgeBase:
        clean = (kb_identifier or "").strip()
        if not clean:
            raise RAGStoreError("INVALID_KB_ID", "Knowledge base identifier cannot be empty.", status_code=400)

        kb: KnowledgeBase | None = None
        try:
            kb_uuid = uuid.UUID(clean)
            kb = self._db.execute(
                select(KnowledgeBase).where(
                    KnowledgeBase.id == kb_uuid,
                    KnowledgeBase.workspace_scope == workspace_scope,
                    KnowledgeBase.is_active.is_(True),
                )
            ).scalar_one_or_none()
        except ValueError:
            kb = self._db.execute(
                select(KnowledgeBase).where(
                    KnowledgeBase.slug == clean.lower(),
                    KnowledgeBase.workspace_scope == workspace_scope,
                    KnowledgeBase.is_active.is_(True),
                )
            ).scalar_one_or_none()

        if kb is None:
            raise RAGStoreError(
                "KNOWLEDGE_BASE_NOT_FOUND",
                f"Knowledge base '{clean}' was not found in this workspace.",
                status_code=404,
            )
        return kb

    def find_duplicate_document(
        self,
        *,
        knowledge_base_id: uuid.UUID,
        sha256_hash: str,
        workspace_scope: str = "local_dev_workspace",
    ) -> KnowledgeDocument | None:
        stmt = select(KnowledgeDocument).where(
            KnowledgeDocument.knowledge_base_id == knowledge_base_id,
            KnowledgeDocument.workspace_scope == workspace_scope,
            KnowledgeDocument.sha256_hash == sha256_hash,
            KnowledgeDocument.is_deleted.is_(False),
            KnowledgeDocument.status == "indexed",
        )
        return self._db.execute(stmt).scalar_one_or_none()

    def create_document_and_job(
        self,
        *,
        kb: KnowledgeBase,
        title: str,
        filename: str,
        file_type: str,
        file_size_bytes: int,
        sha256_hash: str,
        embedding_model: str,
        embedding_dimension: int,
        source_metadata: dict[str, Any],
        workspace_scope: str = "local_dev_workspace",
        owner_label: str = "local_dev_user",
        job_type: str = "ingest",
    ) -> tuple[KnowledgeDocument, IngestionJob]:
        doc = KnowledgeDocument(
            knowledge_base_id=kb.id,
            workspace_scope=workspace_scope,
            owner_label=owner_label,
            title=title,
            filename=filename,
            file_type=file_type,
            file_size_bytes=file_size_bytes,
            sha256_hash=sha256_hash,
            status="processing",
            embedding_model=embedding_model,
            embedding_dimension=embedding_dimension,
            source_metadata=source_metadata,
        )
        self._db.add(doc)
        self._db.flush()

        job = IngestionJob(
            knowledge_base_id=kb.id,
            document_id=doc.id,
            workspace_scope=workspace_scope,
            job_type=job_type,
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        self._db.add(job)
        self._db.commit()
        self._db.refresh(doc)
        self._db.refresh(job)
        return doc, job

    def complete_document_indexing(
        self,
        *,
        doc: KnowledgeDocument,
        job: IngestionJob,
        chunks_with_vectors: list[tuple[Any, list[float]]],
        embedding_model: str,
        embedding_dimension: int,
    ) -> KnowledgeDocument:
        # Clear any stale chunks/vectors (important during reindexing)
        self._db.execute(
            delete(DocumentEmbedding).where(DocumentEmbedding.document_id == doc.id)
        )
        self._db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == doc.id)
        )
        self._db.flush()

        for chunk_seg, vector in chunks_with_vectors:
            chunk_row = DocumentChunk(
                document_id=doc.id,
                knowledge_base_id=doc.knowledge_base_id,
                workspace_scope=doc.workspace_scope,
                chunk_index=chunk_seg.chunk_index,
                content=chunk_seg.content,
                token_estimate=chunk_seg.token_estimate,
                page_number=chunk_seg.page_number,
                section_heading=chunk_seg.section_heading,
                row_reference=chunk_seg.row_reference,
                chunk_metadata=chunk_seg.metadata,
            )
            self._db.add(chunk_row)
            self._db.flush()

            emb_row = DocumentEmbedding(
                chunk_id=chunk_row.id,
                document_id=doc.id,
                knowledge_base_id=doc.knowledge_base_id,
                workspace_scope=doc.workspace_scope,
                embedding_model=embedding_model,
                embedding_dimension=embedding_dimension,
                embedding=vector,
            )
            self._db.add(emb_row)

        doc.status = "indexed"
        doc.error_message = None
        doc.chunk_count = len(chunks_with_vectors)
        doc.embedding_model = embedding_model
        doc.embedding_dimension = embedding_dimension

        job.status = "completed"
        job.chunks_processed = len(chunks_with_vectors)
        job.error_message = None
        job.completed_at = datetime.now(timezone.utc)

        self._db.commit()
        self._db.refresh(doc)
        return doc

    def mark_ingestion_failed(
        self,
        *,
        doc: KnowledgeDocument,
        job: IngestionJob,
        error_message: str,
    ) -> None:
        self._db.execute(delete(DocumentEmbedding).where(DocumentEmbedding.document_id == doc.id))
        self._db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        doc.status = "failed"
        doc.error_message = error_message[:1000]
        doc.chunk_count = 0

        job.status = "failed"
        job.error_message = error_message[:1000]
        job.completed_at = datetime.now(timezone.utc)
        self._db.commit()

    def get_document(
        self,
        *,
        knowledge_base_id: uuid.UUID,
        document_id: str,
        workspace_scope: str = "local_dev_workspace",
    ) -> KnowledgeDocument:
        try:
            doc_uuid = uuid.UUID((document_id or "").strip())
        except ValueError as exc:
            raise RAGStoreError("INVALID_DOCUMENT_ID", "Document ID must be a valid UUID.", status_code=422) from exc

        doc = self._db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.id == doc_uuid,
                KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                KnowledgeDocument.workspace_scope == workspace_scope,
                KnowledgeDocument.is_deleted.is_(False),
            )
        ).scalar_one_or_none()
        if doc is None:
            raise RAGStoreError("DOCUMENT_NOT_FOUND", "Document was not found in this knowledge base.", status_code=404)
        return doc

    def list_documents(
        self,
        *,
        knowledge_base_id: uuid.UUID,
        workspace_scope: str = "local_dev_workspace",
    ) -> list[KnowledgeDocument]:
        stmt = (
            select(KnowledgeDocument)
            .where(
                KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                KnowledgeDocument.workspace_scope == workspace_scope,
                KnowledgeDocument.is_deleted.is_(False),
            )
            .order_by(KnowledgeDocument.created_at.desc())
        )
        return list(self._db.execute(stmt).scalars().all())

    def delete_document(
        self,
        *,
        knowledge_base_id: uuid.UUID,
        document_id: str,
        workspace_scope: str = "local_dev_workspace",
    ) -> KnowledgeDocument:
        doc = self.get_document(
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            workspace_scope=workspace_scope,
        )
        # Explicitly purge all vectors and chunks before flagging document deleted
        self._db.execute(delete(DocumentEmbedding).where(DocumentEmbedding.document_id == doc.id))
        self._db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        doc.is_deleted = True
        doc.status = "deleted"
        doc.chunk_count = 0
        self._db.commit()
        self._db.refresh(doc)
        return doc

    def search_semantic(
        self,
        *,
        knowledge_base_id: uuid.UUID,
        query_vector: list[float],
        embedding_model: str,
        embedding_dimension: int,
        limit: int = 10,
        similarity_threshold: float = 0.0,
        workspace_scope: str = "local_dev_workspace",
        metadata_filters: dict[str, str] | None = None,
    ) -> list[RawRetrievedMatch]:
        distance_expr = DocumentEmbedding.embedding.cosine_distance(query_vector)
        similarity_expr = (1.0 - distance_expr).label("cosine_similarity")

        stmt = (
            select(DocumentChunk, KnowledgeDocument, similarity_expr)
            .join(DocumentEmbedding, DocumentEmbedding.chunk_id == DocumentChunk.id)
            .join(KnowledgeDocument, KnowledgeDocument.id == DocumentChunk.document_id)
            .where(
                DocumentChunk.knowledge_base_id == knowledge_base_id,
                DocumentChunk.workspace_scope == workspace_scope,
                KnowledgeDocument.is_deleted.is_(False),
                KnowledgeDocument.status == "indexed",
                DocumentEmbedding.embedding_model == embedding_model,
                DocumentEmbedding.embedding_dimension == embedding_dimension,
            )
        )

        if metadata_filters:
            if file_type := metadata_filters.get("file_type"):
                stmt = stmt.where(KnowledgeDocument.file_type == file_type.strip().lower())
            if section := metadata_filters.get("section_heading"):
                stmt = stmt.where(DocumentChunk.section_heading.ilike(f"%{section.strip()}%"))
            if doc_id := metadata_filters.get("document_id"):
                try:
                    stmt = stmt.where(KnowledgeDocument.id == uuid.UUID(doc_id.strip()))
                except ValueError:
                    return []

        stmt = stmt.order_by(distance_expr.asc()).limit(max(1, limit))
        rows = self._db.execute(stmt).all()

        results: list[RawRetrievedMatch] = []
        for chunk, doc, sim in rows:
            sim_float = float(sim) if sim is not None else 0.0
            if sim_float < similarity_threshold:
                continue
            results.append(
                RawRetrievedMatch(
                    chunk_id=str(chunk.id),
                    document_id=str(doc.id),
                    knowledge_base_id=str(chunk.knowledge_base_id),
                    document_title=doc.title,
                    filename=doc.filename,
                    file_type=doc.file_type,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    token_estimate=chunk.token_estimate,
                    page_number=chunk.page_number,
                    section_heading=chunk.section_heading,
                    row_reference=chunk.row_reference,
                    chunk_metadata=dict(chunk.chunk_metadata or {}),
                    source_metadata=dict(doc.source_metadata or {}),
                    cosine_similarity=round(sim_float, 6),
                )
            )
        return results

    def search_fulltext(
        self,
        *,
        knowledge_base_id: uuid.UUID,
        query_text: str,
        limit: int = 10,
        workspace_scope: str = "local_dev_workspace",
        metadata_filters: dict[str, str] | None = None,
    ) -> list[RawRetrievedMatch]:
        cleaned_query = (query_text or "").strip()
        if not cleaned_query:
            return []

        ts_vec = func.to_tsvector("english", DocumentChunk.content)
        ts_query = func.websearch_to_tsquery("english", cleaned_query)
        fts_rank = func.ts_rank_cd(ts_vec, ts_query).label("fts_score")

        exact_tokens = _EXACT_ID_TOKEN_RE.findall(cleaned_query.upper())
        predicates = [ts_vec.op("@@")(ts_query)]
        for token in exact_tokens:
            predicates.append(DocumentChunk.content.ilike(f"%{token}%"))

        stmt = (
            select(DocumentChunk, KnowledgeDocument, fts_rank)
            .join(KnowledgeDocument, KnowledgeDocument.id == DocumentChunk.document_id)
            .where(
                DocumentChunk.knowledge_base_id == knowledge_base_id,
                DocumentChunk.workspace_scope == workspace_scope,
                KnowledgeDocument.is_deleted.is_(False),
                KnowledgeDocument.status == "indexed",
                or_(*predicates),
            )
        )

        if metadata_filters:
            if file_type := metadata_filters.get("file_type"):
                stmt = stmt.where(KnowledgeDocument.file_type == file_type.strip().lower())
            if section := metadata_filters.get("section_heading"):
                stmt = stmt.where(DocumentChunk.section_heading.ilike(f"%{section.strip()}%"))
            if doc_id := metadata_filters.get("document_id"):
                try:
                    stmt = stmt.where(KnowledgeDocument.id == uuid.UUID(doc_id.strip()))
                except ValueError:
                    return []

        stmt = stmt.order_by(fts_rank.desc()).limit(max(1, limit))
        rows = self._db.execute(stmt).all()

        results: list[RawRetrievedMatch] = []
        for chunk, doc, score in rows:
            upper_content = chunk.content.upper()
            has_exact = any(tok in upper_content for tok in exact_tokens)
            results.append(
                RawRetrievedMatch(
                    chunk_id=str(chunk.id),
                    document_id=str(doc.id),
                    knowledge_base_id=str(chunk.knowledge_base_id),
                    document_title=doc.title,
                    filename=doc.filename,
                    file_type=doc.file_type,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    token_estimate=chunk.token_estimate,
                    page_number=chunk.page_number,
                    section_heading=chunk.section_heading,
                    row_reference=chunk.row_reference,
                    chunk_metadata=dict(chunk.chunk_metadata or {}),
                    source_metadata=dict(doc.source_metadata or {}),
                    fts_score=round(float(score or 0.0), 6),
                    exact_id_match=has_exact,
                )
            )
        return results
