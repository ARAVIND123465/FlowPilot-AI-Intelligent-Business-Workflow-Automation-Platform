import time
from dataclasses import dataclass, field
from typing import Any

from app.ai.rag.config import RAGConfig
from app.ai.rag.embedding_service import EmbeddingService
from app.ai.rag.vector_store import PGVectorStore, RawRetrievedMatch


@dataclass
class RetrievedChunk:
    """Normalized ranked chunk returned by semantic or hybrid retrieval."""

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
    retrieval_score: float
    cosine_similarity: float | None = None
    fts_score: float | None = None
    rrf_score: float | None = None
    exact_id_match: bool = False
    retrieval_sources: list[str] = field(default_factory=list)
    chunk_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RetrievalResult:
    """Full retrieval response with telemetry and method transparency."""

    knowledge_base_id: str
    knowledge_base_slug: str
    mode: str
    embedding_model: str
    embedding_dimension: int
    chunks: list[RetrievedChunk]
    embedding_latency_ms: float
    retrieval_latency_ms: float


class RAGRetriever:
    """Semantic (cosine) and Hybrid (Vector + PostgreSQL FTS Reciprocal Rank Fusion) retriever."""

    def __init__(
        self,
        *,
        store: PGVectorStore,
        embedding_service: EmbeddingService,
        config: RAGConfig | None = None,
    ) -> None:
        self._store = store
        self._embeddings = embedding_service
        self._config = config or RAGConfig.from_settings()

    async def retrieve(
        self,
        *,
        knowledge_base_identifier: str,
        query: str,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
        use_hybrid: bool | None = None,
        metadata_filters: dict[str, str] | None = None,
        workspace_scope: str = "local_dev_workspace",
    ) -> RetrievalResult:
        kb = self._store.resolve_knowledge_base(
            knowledge_base_identifier,
            workspace_scope=workspace_scope,
        )
        k = max(1, min(top_k or self._config.top_k, 25))
        thresh = self._config.similarity_threshold if similarity_threshold is None else similarity_threshold
        hybrid = self._config.enable_hybrid_default if use_hybrid is None else use_hybrid

        query_vec, emb_ms = await self._embeddings.embed_query(query)

        t0 = time.perf_counter()
        candidate_pool_size = max(k * 3, 15) if hybrid else max(k * 2, 10)
        semantic_hits = self._store.search_semantic(
            knowledge_base_id=kb.id,
            query_vector=query_vec,
            embedding_model=self._embeddings.model_name,
            embedding_dimension=self._embeddings.dimension,
            limit=candidate_pool_size,
            # For hybrid mode, use mild floor on semantic candidates so exact-ID keyword matches still fuse fairly,
            # then enforce semantic floor or hybrid match on final items.
            similarity_threshold=thresh if not hybrid else min(thresh, 0.20),
            workspace_scope=workspace_scope,
            metadata_filters=metadata_filters,
        )

        fts_hits: list[RawRetrievedMatch] = []
        if hybrid:
            fts_hits = self._store.search_fulltext(
                knowledge_base_id=kb.id,
                query_text=query,
                limit=candidate_pool_size,
                workspace_scope=workspace_scope,
                metadata_filters=metadata_filters,
            )

        merged: dict[str, RetrievedChunk] = {}
        rrf_k = self._config.rrf_k

        for rank, item in enumerate(semantic_hits, start=1):
            rrf_part = 1.0 / (rrf_k + rank)
            merged[item.chunk_id] = RetrievedChunk(
                chunk_id=item.chunk_id,
                document_id=item.document_id,
                knowledge_base_id=item.knowledge_base_id,
                document_title=item.document_title,
                filename=item.filename,
                file_type=item.file_type,
                chunk_index=item.chunk_index,
                content=item.content,
                token_estimate=item.token_estimate,
                page_number=item.page_number,
                section_heading=item.section_heading,
                row_reference=item.row_reference,
                retrieval_score=round(rrf_part, 6) if hybrid else (item.cosine_similarity or 0.0),
                cosine_similarity=item.cosine_similarity,
                rrf_score=round(rrf_part, 6) if hybrid else None,
                retrieval_sources=["vector"],
                chunk_metadata=item.chunk_metadata,
            )

        if hybrid:
            for rank, item in enumerate(fts_hits, start=1):
                rrf_part = 1.0 / (rrf_k + rank)
                if item.exact_id_match:
                    rrf_part *= 1.5  # Deterministic boost when exact policy/order ID matches verbatim
                existing = merged.get(item.chunk_id)
                if existing is not None:
                    new_rrf = round((existing.rrf_score or 0.0) + rrf_part, 6)
                    existing.rrf_score = new_rrf
                    existing.retrieval_score = new_rrf
                    existing.fts_score = item.fts_score
                    existing.exact_id_match = existing.exact_id_match or item.exact_id_match
                    existing.retrieval_sources.append("fulltext")
                else:
                    merged[item.chunk_id] = RetrievedChunk(
                        chunk_id=item.chunk_id,
                        document_id=item.document_id,
                        knowledge_base_id=item.knowledge_base_id,
                        document_title=item.document_title,
                        filename=item.filename,
                        file_type=item.file_type,
                        chunk_index=item.chunk_index,
                        content=item.content,
                        token_estimate=item.token_estimate,
                        page_number=item.page_number,
                        section_heading=item.section_heading,
                        row_reference=item.row_reference,
                        retrieval_score=round(rrf_part, 6),
                        fts_score=item.fts_score,
                        rrf_score=round(rrf_part, 6),
                        exact_id_match=item.exact_id_match,
                        retrieval_sources=["fulltext"],
                        chunk_metadata=item.chunk_metadata,
                    )

        # Deduplicate identical chunk content while preserving highest-scoring copy
        ordered = sorted(merged.values(), key=lambda c: c.retrieval_score, reverse=True)
        deduped: list[RetrievedChunk] = []
        seen_normalized: set[str] = set()
        for chunk in ordered:
            # Guard in hybrid mode against purely noisy low-similarity hits without keyword/exact-ID support
            if (
                hybrid
                and "fulltext" not in chunk.retrieval_sources
                and chunk.cosine_similarity is not None
                and chunk.cosine_similarity < thresh
            ):
                continue
            norm = " ".join(chunk.content.lower().split())
            if norm in seen_normalized:
                continue
            seen_normalized.add(norm)
            deduped.append(chunk)
            if len(deduped) >= k:
                break

        ret_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return RetrievalResult(
            knowledge_base_id=str(kb.id),
            knowledge_base_slug=kb.slug,
            mode="hybrid_rrf" if hybrid else "semantic_cosine",
            embedding_model=self._embeddings.model_name,
            embedding_dimension=self._embeddings.dimension,
            chunks=deduped,
            embedding_latency_ms=emb_ms,
            retrieval_latency_ms=ret_ms,
        )
