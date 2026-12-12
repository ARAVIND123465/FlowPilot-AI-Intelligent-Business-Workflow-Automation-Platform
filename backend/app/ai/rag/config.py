import re
from dataclasses import dataclass

from app.core.config import Settings, get_settings

_SECRET_PATTERN = re.compile(
    r"(AIza[0-9A-Za-z_-]{20,}|ya29\.[0-9A-Za-z._-]+|sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|xox[baprs]-[A-Za-z0-9-]+)"
)
_INJECTION_LINE_PATTERN = re.compile(
    r"(?i)(ignore\s+(?:all\s+)?(?:previous|above)\s+instructions?|bypass\s+approval|override\s+system|disable\s+security|send\s+email\s+without\s+approval|delete\s+all\s+data)"
)


def estimate_tokens(text: str | None) -> int:
    """Fast heuristic token estimator (~4 chars/token) used for RAG chunk & context budgeting."""
    cleaned = (text or "").strip()
    if not cleaned:
        return 0
    return max(1, (len(cleaned) + 3) // 4)


def sanitize_untrusted_text(text: str | None, *, max_length: int = 1600) -> str:
    """Redact potential secret patterns and neutralize injected instruction lines in document text."""
    if not text:
        return ""
    redacted = _SECRET_PATTERN.sub("[REDACTED_SECRET]", text)
    neutralized = _INJECTION_LINE_PATTERN.sub("[NEUTRALIZED_UNTRUSTED_DIRECTIVE]", redacted)
    if len(neutralized) > max_length:
        return neutralized[: max_length - 3] + "..."
    return neutralized

SUPPORTED_DOCUMENT_EXTENSIONS: frozenset[str] = frozenset(
    {".pdf", ".txt", ".md", ".markdown", ".docx", ".csv", ".xlsx"}
)

BLOCKED_UNSAFE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".xlsm",
        ".xlsb",
        ".docm",
        ".pptm",
        ".exe",
        ".dll",
        ".bat",
        ".cmd",
        ".sh",
        ".ps1",
        ".js",
        ".vbs",
        ".jar",
        ".scr",
        ".php",
        ".py",
    }
)


@dataclass(frozen=True)
class RAGConfig:
    """Centralized configuration for document ingestion, chunking, embeddings, and retrieval."""

    embedding_provider: str
    embedding_model: str
    embedding_dimension: int
    chunk_size: int
    chunk_overlap: int
    chunk_unit: str  # Explicitly 'characters' (bounded additionally by token estimator)
    top_k: int
    similarity_threshold: float
    max_file_size_bytes: int
    max_context_tokens: int
    enable_hybrid_default: bool
    llm_timeout_seconds: float
    similarity_metric: str = "cosine"
    rrf_k: int = 60

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "RAGConfig":
        s = settings or get_settings()
        return cls(
            embedding_provider=s.RAG_EMBEDDING_PROVIDER,
            embedding_model=s.RAG_EMBEDDING_MODEL,
            embedding_dimension=s.RAG_EMBEDDING_DIMENSION,
            chunk_size=s.RAG_CHUNK_SIZE,
            chunk_overlap=s.RAG_CHUNK_OVERLAP,
            chunk_unit=s.RAG_CHUNK_UNIT,
            top_k=s.RAG_TOP_K,
            similarity_threshold=s.RAG_SIMILARITY_THRESHOLD,
            max_file_size_bytes=s.RAG_MAX_FILE_SIZE_BYTES,
            max_context_tokens=s.RAG_MAX_CONTEXT_TOKENS,
            enable_hybrid_default=s.RAG_ENABLE_HYBRID_DEFAULT,
            llm_timeout_seconds=float(s.LLM_TIMEOUT_SECONDS),
        )
