from dataclasses import dataclass

from app.core.config import Settings, get_settings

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
