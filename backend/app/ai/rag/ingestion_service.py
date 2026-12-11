from dataclasses import dataclass
from typing import Any

from app.ai.rag.chunker import DocumentChunker
from app.ai.rag.config import RAGConfig
from app.ai.rag.document_loader import validate_and_load_document
from app.ai.rag.embedding_service import EmbeddingService
from app.ai.rag.text_extractor import ExtractedSegment, extract_document_segments
from app.ai.rag.vector_store import PGVectorStore, RAGStoreError
from app.db.models.rag import KnowledgeDocument


@dataclass
class IngestionOutcome:
    """Result returned by IngestionService after ingesting or reindexing a document."""

    document: KnowledgeDocument
    duplicate_skipped: bool
    job_id: str | None
    chunks_created: int
    embedding_latency_ms: float


class IngestionService:
    """Coordinates file validation, deduplication, extraction, chunking, embedding, and DB save."""

    def __init__(
        self,
        *,
        store: PGVectorStore,
        embedding_service: EmbeddingService,
        chunker: DocumentChunker | None = None,
        config: RAGConfig | None = None,
    ) -> None:
        self._store = store
        self._embeddings = embedding_service
        self._config = config or RAGConfig.from_settings()
        self._chunker = chunker or DocumentChunker(
            chunk_size=self._config.chunk_size,
            chunk_overlap=self._config.chunk_overlap,
        )

    async def ingest_document(
        self,
        *,
        knowledge_base_identifier: str,
        filename: str,
        raw_bytes: bytes,
        title: str | None = None,
        source_metadata: dict[str, Any] | None = None,
        workspace_scope: str = "local_dev_workspace",
        owner_label: str = "local_dev_user",
        allow_duplicate: bool = False,
    ) -> IngestionOutcome:
        kb = self._store.resolve_knowledge_base(
            knowledge_base_identifier,
            workspace_scope=workspace_scope,
        )
        if kb.embedding_dimension != self._embeddings.dimension:
            raise RAGStoreError(
                "EMBEDDING_DIMENSION_CONFLICT",
                (
                    f"Knowledge base '{kb.slug}' requires {kb.embedding_dimension}-dim vectors, "
                    f"but active embedding service produces {self._embeddings.dimension}-dim vectors."
                ),
                status_code=409,
            )

        payload = validate_and_load_document(
            filename=filename,
            raw_bytes=raw_bytes,
            config=self._config,
        )

        if not allow_duplicate:
            existing = self._store.find_duplicate_document(
                knowledge_base_id=kb.id,
                sha256_hash=payload.sha256_hash,
                workspace_scope=workspace_scope,
            )
            if existing is not None:
                return IngestionOutcome(
                    document=existing,
                    duplicate_skipped=True,
                    job_id=None,
                    chunks_created=existing.chunk_count,
                    embedding_latency_ms=0.0,
                )

        doc_title = (title or payload.safe_filename).strip()[:255]
        doc, job = self._store.create_document_and_job(
            kb=kb,
            title=doc_title,
            filename=payload.safe_filename,
            file_type=payload.file_type,
            file_size_bytes=payload.file_size_bytes,
            sha256_hash=payload.sha256_hash,
            embedding_model=self._embeddings.model_name,
            embedding_dimension=self._embeddings.dimension,
            source_metadata=source_metadata or {},
            workspace_scope=workspace_scope,
            owner_label=owner_label,
            job_type="ingest",
        )

        try:
            segments = extract_document_segments(payload)
            chunks = self._chunker.chunk_segments(
                segments=segments,
                document_title=doc_title,
                filename=payload.safe_filename,
            )
            if not chunks:
                raise ValueError("Document extraction produced zero text chunks.")

            emb_result = await self._embeddings.embed_documents([c.content for c in chunks])
            paired = list(zip(chunks, emb_result.vectors, strict=True))
            saved_doc = self._store.complete_document_indexing(
                doc=doc,
                job=job,
                chunks_with_vectors=paired,
                embedding_model=emb_result.model,
                embedding_dimension=emb_result.dimension,
            )
            return IngestionOutcome(
                document=saved_doc,
                duplicate_skipped=False,
                job_id=str(job.id),
                chunks_created=len(chunks),
                embedding_latency_ms=emb_result.latency_ms,
            )
        except Exception as exc:
            self._store.mark_ingestion_failed(
                doc=doc,
                job=job,
                error_message=getattr(exc, "message", str(exc)),
            )
            raise

    async def reindex_document(
        self,
        *,
        knowledge_base_identifier: str,
        document_id: str,
        workspace_scope: str = "local_dev_workspace",
    ) -> IngestionOutcome:
        kb = self._store.resolve_knowledge_base(
            knowledge_base_identifier,
            workspace_scope=workspace_scope,
        )
        doc = self._store.get_document(
            knowledge_base_id=kb.id,
            document_id=document_id,
            workspace_scope=workspace_scope,
        )
        if kb.embedding_dimension != self._embeddings.dimension:
            raise RAGStoreError(
                "EMBEDDING_DIMENSION_CONFLICT",
                "Cannot reindex document with mismatched vector dimensions.",
                status_code=409,
            )

        existing_chunks = list(doc.chunks)
        if not existing_chunks:
            raise RAGStoreError(
                "NO_SOURCE_CHUNKS",
                "Document has no stored text segments available for reindexing.",
                status_code=400,
            )

        segments = [
            ExtractedSegment(
                text=c.content,
                page_number=c.page_number,
                section_heading=c.section_heading,
                row_reference=c.row_reference,
                metadata=dict(c.chunk_metadata or {}),
            )
            for c in existing_chunks
        ]

        chunks = self._chunker.chunk_segments(
            segments=segments,
            document_title=doc.title,
            filename=doc.filename,
        )
        emb_result = await self._embeddings.embed_documents([c.content for c in chunks])
        paired = list(zip(chunks, emb_result.vectors, strict=True))

        from datetime import datetime, timezone
        from app.db.models.rag import IngestionJob

        job = IngestionJob(
            knowledge_base_id=kb.id,
            document_id=doc.id,
            workspace_scope=workspace_scope,
            job_type="reindex",
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        self._store._db.add(job)
        self._store._db.commit()
        self._store._db.refresh(job)

        saved_doc = self._store.complete_document_indexing(
            doc=doc,
            job=job,
            chunks_with_vectors=paired,
            embedding_model=emb_result.model,
            embedding_dimension=emb_result.dimension,
        )
        return IngestionOutcome(
            document=saved_doc,
            duplicate_skipped=False,
            job_id=str(job.id),
            chunks_created=len(chunks),
            embedding_latency_ms=emb_result.latency_ms,
        )
