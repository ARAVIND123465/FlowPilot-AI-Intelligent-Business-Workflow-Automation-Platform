import re

from app.ai.rag.retriever import RetrievedChunk

_EXACT_ID_RE = re.compile(r"\b[A-Z]{2,8}-\d{2,10}\b")


class HybridReranker:
    """Optional zero-LLM deterministic tie-breaker promoting exact policy/order identifiers."""

    @staticmethod
    def rerank(*, query: str, chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
        if len(chunks) <= 1:
            return chunks

        exact_tokens = _EXACT_ID_RE.findall((query or "").upper())
        if not exact_tokens:
            return chunks

        def _score(item: RetrievedChunk) -> tuple[int, float]:
            text_upper = item.content.upper()
            hits = sum(1 for tok in exact_tokens if tok in text_upper)
            return (hits, item.retrieval_score)

        return sorted(chunks, key=_score, reverse=True)
