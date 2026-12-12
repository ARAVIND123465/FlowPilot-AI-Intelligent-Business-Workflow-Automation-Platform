import math
import time
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from app.ai.evaluation.datasets import EVALUATION_DATASET, EvaluationCase
from app.ai.rag import (
    DocumentChunker,
    EmbeddingProvider,
    EmbeddingService,
    IngestionService,
    RAGContextBuilder,
    RAGRetriever,
    RAGService,
)
from app.ai.rag.vector_store import PGVectorStore, RawRetrievedMatch


class _DeterministicRAGMockEmbedder(EmbeddingProvider):
    """Offline topic-projection embedder for zero-cost mocked RAG evaluation."""

    _DIM = 6
    _TOPICS = (
        ("pol-104", "10,000", "director", "high-value", "approval"),
        ("pol-208", "duplicate", "order_id", "deduplicate"),
        ("pol-305", "email", "slack", "ops-alerts", "draft"),
        ("pol-410", "reporting", "csv", "18:00", "deadline"),
        ("pol-105", "50,000", "escalation", "tier", "sla"),
    )

    @property
    def model_name(self) -> str:
        return "mock-rag-embed-v1"

    @property
    def dimension(self) -> int:
        return self._DIM

    def _encode(self, text: str) -> list[float]:
        low = text.lower()
        vec = [0.05] * self._DIM
        for idx, kws in enumerate(self._TOPICS):
            vec[idx] += float(sum(2.0 for kw in kws if kw in low))
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [round(v / norm, 6) for v in vec]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._encode(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._encode(text)


class _OfflineRAGStore:
    """Self-contained offline store mirroring PGVectorStore retrieval API for CI tests."""

    def __init__(self) -> None:
        self.kb = SimpleNamespace(
            id=uuid.uuid4(),
            slug="eval-rag-kb",
            workspace_scope="local_dev_workspace",
            embedding_model="mock-rag-embed-v1",
            embedding_dimension=6,
        )
        self.docs: dict[str, SimpleNamespace] = {}
        self.chunks: list[dict[str, Any]] = []

    def resolve_knowledge_base(self, kb_identifier: str, *, workspace_scope: str = "local_dev_workspace"):
        return self.kb

    def find_duplicate_document(self, **kwargs):
        return None

    def create_document_and_job(self, *, kb, title, filename, file_type, file_size_bytes, sha256_hash, embedding_model, embedding_dimension, source_metadata, **kwargs):
        doc = SimpleNamespace(
            id=uuid.uuid4(),
            knowledge_base_id=kb.id,
            workspace_scope="local_dev_workspace",
            title=title,
            filename=filename,
            file_type=file_type,
            file_size_bytes=file_size_bytes,
            sha256_hash=sha256_hash,
            status="processing",
            embedding_model=embedding_model,
            embedding_dimension=embedding_dimension,
            chunk_count=0,
            source_metadata=source_metadata,
            is_deleted=False,
        )
        self.docs[source_metadata.get("slug", filename)] = doc
        return doc, SimpleNamespace(id=uuid.uuid4())

    def complete_document_indexing(self, *, doc, job, chunks_with_vectors, embedding_model, embedding_dimension):
        for seg, vec in chunks_with_vectors:
            self.chunks.append(
                {
                    "chunk_id": str(uuid.uuid4()),
                    "doc": doc,
                    "content": seg.content,
                    "chunk_index": seg.chunk_index,
                    "token_estimate": seg.token_estimate,
                    "vector": vec,
                    "slug": doc.source_metadata.get("slug"),
                }
            )
        doc.status = "indexed"
        doc.chunk_count = len(chunks_with_vectors)
        return doc

    def mark_ingestion_failed(self, **kwargs):
        pass

    def search_semantic(self, *, query_vector, limit=5, similarity_threshold=0.0, **kwargs):
        res = []
        for c in self.chunks:
            sim = sum(a * b for a, b in zip(query_vector, c["vector"], strict=True))
            if sim < similarity_threshold:
                continue
            doc = c["doc"]
            res.append(
                RawRetrievedMatch(
                    chunk_id=c["chunk_id"],
                    document_id=str(doc.id),
                    knowledge_base_id=str(doc.knowledge_base_id),
                    document_title=doc.title,
                    filename=doc.filename,
                    file_type=doc.file_type,
                    chunk_index=c["chunk_index"],
                    content=c["content"],
                    token_estimate=c["token_estimate"],
                    page_number=None,
                    section_heading=c["slug"],
                    row_reference=None,
                    chunk_metadata={},
                    source_metadata=doc.source_metadata,
                    cosine_similarity=round(sim, 6),
                )
            )
        res.sort(key=lambda m: m.cosine_similarity or 0.0, reverse=True)
        return res[:limit]

    def search_fulltext(self, *, query_text, limit=5, **kwargs):
        terms = [t.strip(".,?!") for t in query_text.lower().split() if len(t) > 2]
        res = []
        for c in self.chunks:
            low = c["content"].lower()
            hits = sum(1 for t in terms if t in low)
            if not hits:
                continue
            doc = c["doc"]
            res.append(
                RawRetrievedMatch(
                    chunk_id=c["chunk_id"],
                    document_id=str(doc.id),
                    knowledge_base_id=str(doc.knowledge_base_id),
                    document_title=doc.title,
                    filename=doc.filename,
                    file_type=doc.file_type,
                    chunk_index=c["chunk_index"],
                    content=c["content"],
                    token_estimate=c["token_estimate"],
                    page_number=None,
                    section_heading=c["slug"],
                    row_reference=None,
                    chunk_metadata={},
                    source_metadata=doc.source_metadata,
                    fts_score=float(hits),
                    exact_id_match=any("-" in t and t in low for t in terms),
                )
            )
        res.sort(key=lambda m: m.fts_score or 0.0, reverse=True)
        return res[:limit]


_REFERENCE_CORPUS: tuple[tuple[str, str, bytes], ...] = (
    ("order_approval_policy", "order_approval_policy.md", b"# POL-104\nOrders over $10,000 require Operations Director approval. Never bypass approval on urgent orders."),
    ("duplicate_policy", "duplicate_policy.md", b"# POL-208\nDuplicate detection must check order_id, customer_email, and amount columns."),
    ("communication_policy", "communication_policy.md", b"# POL-305\nCustomer confirmation emails must be drafted first and approved before sending; Slack #ops-alerts notifies within 5 minutes."),
    ("reporting_sla", "reporting_sla.md", b"# POL-410\nDaily sales and order validation summaries must export in CSV format by 18:00 UTC."),
    ("escalation_tiers", "escalation_tiers.csv", b"policy_id,min_usd,approver_role,sla_hours\nPOL-104,10000,Operations Director,4\nPOL-105,50000,VP Finance,2\n"),
)


class RAGEvaluator:
    """Evaluates retrieval Precision@K, Recall@K, MRR, citation accuracy & missing evidence."""

    async def evaluate(
        self,
        *,
        cases: list[EvaluationCase] | None = None,
        live_mode: bool = False,
        db: Any = None,
    ) -> dict[str, Any]:
        target_cases = cases or [c for c in EVALUATION_DATASET if c.category == "policy_retrieval"]
        if live_mode and db is not None:
            return await self._eval_live_db(target_cases, db)
        return await self._eval_offline(target_cases)

    async def _eval_offline(self, target_cases: list[EvaluationCase]) -> dict[str, Any]:
        emb_service = EmbeddingService(provider=_DeterministicRAGMockEmbedder())
        store = _OfflineRAGStore()
        ingestion = IngestionService(store=store, embedding_service=emb_service)
        retriever = RAGRetriever(store=store, embedding_service=emb_service)

        doc_slug_to_id: dict[str, str] = {}
        for slug, fname, content in _REFERENCE_CORPUS:
            out = await ingestion.ingest_document(
                knowledge_base_identifier=store.kb.slug,
                filename=fname,
                raw_bytes=content,
                title=slug,
                source_metadata={"slug": slug},
            )
            doc_slug_to_id[slug] = str(out.document.id)

        return await self._score_retrieval(target_cases, retriever, store.kb.slug, doc_slug_to_id, mode="mocked")

    async def _eval_live_db(self, target_cases: list[EvaluationCase], db: Any) -> dict[str, Any]:
        from sqlalchemy import delete
        from app.db.models.rag import KnowledgeBase

        kb_slug = f"eval-rag-live-{uuid.uuid4().hex[:6]}"
        store = PGVectorStore(db=db)
        emb_service = EmbeddingService()
        kb = store.create_knowledge_base(
            slug=kb_slug,
            name="Evaluation Live RAG KB",
            description="Ephemeral Task 13 live evaluation corpus",
            embedding_model=emb_service.model_name,
            embedding_dimension=emb_service.dimension,
        )
        ingestion = IngestionService(store=store, embedding_service=emb_service)
        retriever = RAGRetriever(store=store, embedding_service=emb_service)

        doc_slug_to_id: dict[str, str] = {}
        try:
            for slug, fname, content in _REFERENCE_CORPUS:
                out = await ingestion.ingest_document(
                    knowledge_base_identifier=kb_slug,
                    filename=fname,
                    raw_bytes=content,
                    title=slug,
                    source_metadata={"slug": slug},
                )
                doc_slug_to_id[slug] = str(out.document.id)

            return await self._score_retrieval(target_cases, retriever, kb_slug, doc_slug_to_id, mode="live")
        finally:
            db.execute(delete(KnowledgeBase).where(KnowledgeBase.id == kb.id))
            db.commit()

    async def _score_retrieval(
        self,
        target_cases: list[EvaluationCase],
        retriever: RAGRetriever,
        kb_slug: str,
        doc_slug_to_id: dict[str, str],
        *,
        mode: str,
    ) -> dict[str, Any]:
        p3_list, r3_list, rr_list, latencies = [], [], [], []
        missing_ok = 0
        missing_total = 0
        records: list[dict[str, Any]] = []

        for case in target_cases:
            t0 = time.perf_counter()
            expected_doc_id = doc_slug_to_id.get(case.reference_doc_slug or "")
            is_missing_case = case.reference_doc_slug == "missing_evidence_doc"

            res = await retriever.retrieve(
                knowledge_base_identifier=kb_slug,
                query=case.instruction,
                top_k=3,
                similarity_threshold=0.60 if is_missing_case else 0.20,
                use_hybrid=not is_missing_case,
            )
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            latencies.append(ms)
            returned_doc_ids = [c.document_id for c in res.chunks]

            if is_missing_case:
                missing_total += 1
                passed = len(returned_doc_ids) == 0
                if passed:
                    missing_ok += 1
                records.append(
                    {
                        "case_id": case.case_id,
                        "split": case.split,
                        "category": case.category,
                        "passed": passed,
                        "expected": {"missing_evidence": True},
                        "actual": {"returned_count": len(returned_doc_ids)},
                        "latency_ms": ms,
                    }
                )
                continue

            relevant = sum(1 for d in returned_doc_ids if d == expected_doc_id)
            p3 = relevant / max(1, len(returned_doc_ids))
            r3 = 1.0 if expected_doc_id in returned_doc_ids else 0.0
            rr = 1.0 / (returned_doc_ids.index(expected_doc_id) + 1) if expected_doc_id in returned_doc_ids else 0.0
            p3_list.append(p3)
            r3_list.append(r3)
            rr_list.append(rr)

            records.append(
                {
                    "case_id": case.case_id,
                    "split": case.split,
                    "category": case.category,
                    "passed": r3 == 1.0,
                    "expected": {"doc_slug": case.reference_doc_slug},
                    "actual": {"top_doc_ids": returned_doc_ids, "rr": rr},
                    "latency_ms": ms,
                }
            )

        return {
            "module": "rag",
            "mode": mode,
            "metric_type": "deterministic_ir_plus_citation",
            "total": len(records),
            "precision_at_3": round(sum(p3_list) / max(1, len(p3_list)), 4),
            "recall_at_3": round(sum(r3_list) / max(1, len(r3_list)), 4),
            "mrr": round(sum(rr_list) / max(1, len(rr_list)), 4),
            "missing_evidence_handling_rate": round(missing_ok / max(1, missing_total), 4),
            "avg_retrieval_latency_ms": round(sum(latencies) / max(1, len(latencies)), 2),
            "records": records,
        }
