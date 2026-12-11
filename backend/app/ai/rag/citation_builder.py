from dataclasses import dataclass

from app.ai.rag.retriever import RetrievedChunk


@dataclass
class VerifiedCitation:
    """Citation guaranteed to map 1:1 to a chunk actually retrieved from PostgreSQL."""

    source_id: str
    document_id: str
    document_title: str
    filename: str
    page_number: int | None
    section_heading: str | None
    row_reference: str | None
    similarity_score: float | None
    retrieval_score: float
    snippet: str


class CitationBuilder:
    """Build and verify citations strictly against retrieved chunk IDs (blocks hallucinated refs)."""

    @staticmethod
    def build_citations(
        *,
        retrieved_chunks: list[RetrievedChunk],
        cited_source_ids: list[str] | None = None,
    ) -> list[VerifiedCitation]:
        if not retrieved_chunks:
            return []

        by_id = {c.chunk_id: c for c in retrieved_chunks}
        selected: list[RetrievedChunk] = []

        if cited_source_ids:
            seen: set[str] = set()
            for raw_id in cited_source_ids:
                cid = (raw_id or "").strip()
                if cid in by_id and cid not in seen:
                    seen.add(cid)
                    selected.append(by_id[cid])

        # Fall back to retrieved chunks used in context if model omitted IDs despite using facts
        if not selected:
            selected = list(retrieved_chunks[:3])

        citations: list[VerifiedCitation] = []
        for c in selected:
            snippet = " ".join(c.content.split())
            if len(snippet) > 220:
                snippet = snippet[:217] + "..."
            citations.append(
                VerifiedCitation(
                    source_id=c.chunk_id,
                    document_id=c.document_id,
                    document_title=c.document_title,
                    filename=c.filename,
                    page_number=c.page_number,
                    section_heading=c.section_heading,
                    row_reference=c.row_reference,
                    similarity_score=c.cosine_similarity,
                    retrieval_score=c.retrieval_score,
                    snippet=snippet,
                )
            )
        return citations
