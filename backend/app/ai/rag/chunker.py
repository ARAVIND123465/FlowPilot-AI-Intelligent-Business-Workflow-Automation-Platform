from dataclasses import dataclass, field
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ai.memory.summarizer import estimate_tokens
from app.ai.rag.config import RAGConfig
from app.ai.rag.text_extractor import ExtractedSegment


@dataclass
class ChunkedSegment:
    """Single document chunk preserving source location metadata and token estimate."""

    chunk_index: int
    content: str
    token_estimate: int
    page_number: int | None = None
    section_heading: str | None = None
    row_reference: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class DocumentChunker:
    """Paragraph- and structure-aware chunker using LangChain RecursiveCharacterTextSplitter."""

    def __init__(
        self,
        *,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        max_tokens_per_chunk: int = 350,
    ) -> None:
        cfg = RAGConfig.from_settings()
        self.chunk_size = max(200, chunk_size or cfg.chunk_size)
        self.chunk_overlap = max(0, min(chunk_overlap if chunk_overlap is not None else cfg.chunk_overlap, self.chunk_size // 2))
        self.max_tokens_per_chunk = max(80, max_tokens_per_chunk)
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", ". ", "; ", " ", ""],
            length_function=len,
        )

    def chunk_segments(
        self,
        *,
        segments: list[ExtractedSegment],
        document_title: str,
        filename: str,
    ) -> list[ChunkedSegment]:
        """Split extracted segments into bounded overlapping chunks preserving provenance."""
        chunks: list[ChunkedSegment] = []
        idx = 0
        for seg in segments:
            text = (seg.text or "").strip()
            if not text:
                continue
            pieces = self._splitter.split_text(text)
            for piece in pieces:
                cleaned = piece.strip()
                if not cleaned:
                    continue
                # Token-aware guard: if dense tokens exceed max_tokens_per_chunk, split further by chars
                tok_est = estimate_tokens(cleaned)
                if tok_est > self.max_tokens_per_chunk:
                    sub_char_limit = max(200, self.max_tokens_per_chunk * 3)
                    sub_splitter = RecursiveCharacterTextSplitter(
                        chunk_size=sub_char_limit,
                        chunk_overlap=min(self.chunk_overlap, sub_char_limit // 4),
                        separators=["\n", ". ", " ", ""],
                    )
                    sub_pieces = sub_splitter.split_text(cleaned)
                else:
                    sub_pieces = [cleaned]

                for sub in sub_pieces:
                    final_text = sub.strip()
                    if not final_text:
                        continue
                    chunks.append(
                        ChunkedSegment(
                            chunk_index=idx,
                            content=final_text,
                            token_estimate=estimate_tokens(final_text),
                            page_number=seg.page_number,
                            section_heading=seg.section_heading,
                            row_reference=seg.row_reference,
                            metadata={
                                "document_title": document_title,
                                "filename": filename,
                                "chunk_unit": "characters",
                                "configured_chunk_size": self.chunk_size,
                                "configured_chunk_overlap": self.chunk_overlap,
                                **seg.metadata,
                            },
                        )
                    )
                    idx += 1
        return chunks
