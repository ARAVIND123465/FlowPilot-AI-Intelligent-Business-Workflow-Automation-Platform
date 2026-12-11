from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class KnowledgeBaseCreateRequest(BaseModel):
    """Request body for POST /api/v1/knowledge-bases."""

    model_config = ConfigDict(extra="forbid")

    slug: str = Field(
        ...,
        min_length=2,
        max_length=120,
        pattern=r"^[a-z0-9][a-z0-9-_]*$",
        examples=["demo-knowledge-base"],
    )
    name: str = Field(..., min_length=2, max_length=200, examples=["Demo Business Knowledge Base"])
    description: str = Field(default="", max_length=1000)


class KnowledgeBaseView(BaseModel):
    """Serialized KnowledgeBase metadata."""

    id: str
    slug: str
    name: str
    description: str
    workspace_scope: str
    embedding_model: str
    embedding_dimension: int
    created_at: datetime
    updated_at: datetime


class KnowledgeBaseListResponse(BaseModel):
    """List response for GET /api/v1/knowledge-bases."""

    status: str = "success"
    total: int
    knowledge_bases: list[KnowledgeBaseView]


class KnowledgeDocumentView(BaseModel):
    """Serialized indexed document metadata & lifecycle status."""

    id: str
    knowledge_base_id: str
    title: str
    filename: str
    file_type: str
    file_size_bytes: int
    sha256_hash: str
    status: str
    error_message: str | None = None
    embedding_model: str
    embedding_dimension: int
    chunk_count: int
    source_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class DocumentUploadResponse(BaseModel):
    """Response for POST /api/v1/knowledge-bases/{kb_id}/documents."""

    status: str = "success"
    duplicate_skipped: bool = False
    job_id: str | None = None
    chunks_created: int
    embedding_latency_ms: float
    document: KnowledgeDocumentView


class DocumentListResponse(BaseModel):
    """Response for GET /api/v1/knowledge-bases/{kb_id}/documents."""

    status: str = "success"
    knowledge_base_id: str
    total: int
    documents: list[KnowledgeDocumentView]


class DocumentDeleteResponse(BaseModel):
    """Response for DELETE /api/v1/knowledge-bases/{kb_id}/documents/{document_id}."""

    status: str = "success"
    document_id: str
    deleted: bool = True


class RAGSearchRequest(BaseModel):
    """Request body for POST /api/v1/ai/rag/search."""

    model_config = ConfigDict(extra="forbid")

    knowledge_base_id: str = Field(..., min_length=1, max_length=128, examples=["demo-knowledge-base"])
    query: str = Field(..., min_length=2, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=-1.0, le=1.0)
    use_hybrid: bool | None = None
    metadata_filters: dict[str, str] | None = None

    @field_validator("query")
    @classmethod
    def check_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Search query cannot be empty.")
        return cleaned


class RetrievedChunkView(BaseModel):
    """Single retrieved excerpt returned from semantic or hybrid search."""

    chunk_id: str
    document_id: str
    document_title: str
    filename: str
    file_type: str
    chunk_index: int
    content: str
    page_number: int | None = None
    section_heading: str | None = None
    row_reference: str | None = None
    retrieval_score: float
    cosine_similarity: float | None = None
    fts_score: float | None = None
    rrf_score: float | None = None
    retrieval_sources: list[str] = Field(default_factory=list)


class RAGSearchResponse(BaseModel):
    """Response for POST /api/v1/ai/rag/search."""

    status: str = "success"
    knowledge_base_id: str
    knowledge_base_slug: str
    mode: str
    similarity_metric_note: str = (
        "Scores are geometric similarity / Reciprocal Rank Fusion ranking values, not probabilities."
    )
    embedding_model: str
    embedding_dimension: int
    embedding_latency_ms: float
    retrieval_latency_ms: float
    total_results: int
    results: list[RetrievedChunkView]


class RAGQueryRequest(BaseModel):
    """Request body for POST /api/v1/ai/rag/query."""

    model_config = ConfigDict(extra="forbid")

    knowledge_base_id: str = Field(..., min_length=1, max_length=128, examples=["demo-knowledge-base"])
    question: str = Field(
        ...,
        min_length=2,
        max_length=2000,
        examples=["What is the approval policy for high-value customer orders?"],
    )
    top_k: int | None = Field(default=None, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=-1.0, le=1.0)
    use_hybrid: bool | None = None
    metadata_filters: dict[str, str] | None = None
    conversation_context: str | None = Field(default=None, max_length=1000)

    @field_validator("question")
    @classmethod
    def check_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        return cleaned


class CitationView(BaseModel):
    """Verified citation mapped strictly to retrieved PostgreSQL chunk IDs."""

    source_id: str
    document_id: str
    document_title: str
    filename: str
    page_number: int | None = None
    section_heading: str | None = None
    row_reference: str | None = None
    similarity_score: float | None = None
    retrieval_score: float
    snippet: str


class RAGQueryResponse(BaseModel):
    """Grounded response for POST /api/v1/ai/rag/query."""

    status: str = "success"
    knowledge_base_id: str
    knowledge_base_slug: str
    question: str
    answer: str
    missing_evidence: bool
    missing_details: str | None = None
    citations: list[CitationView]
    mode: str
    embedding_model: str
    embedding_dimension: int
    embedding_latency_ms: float
    retrieval_latency_ms: float
    generation_latency_ms: float
    context_tokens: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
