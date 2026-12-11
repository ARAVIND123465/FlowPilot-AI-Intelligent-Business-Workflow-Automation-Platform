from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.ai.base import LLMError
from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.ai.rag import (
    EmbeddingService,
    EmbeddingServiceError,
    IngestionService,
    PGVectorStore,
    RAGDocumentValidationError,
    RAGExtractionError,
    RAGRetriever,
    RAGService,
    RAGStoreError,
)
from app.api.routes.llm import ensure_local_development_only
from app.core.config import Settings, get_settings
from app.db.models.rag import KnowledgeBase, KnowledgeDocument
from app.db.session import get_db
from app.schemas.rag import (
    CitationView,
    DocumentDeleteResponse,
    DocumentListResponse,
    DocumentUploadResponse,
    KnowledgeBaseCreateRequest,
    KnowledgeBaseListResponse,
    KnowledgeBaseView,
    KnowledgeDocumentView,
    RAGQueryRequest,
    RAGQueryResponse,
    RAGSearchRequest,
    RAGSearchResponse,
    RetrievedChunkView,
)

knowledge_bases_router = APIRouter(
    prefix="/knowledge-bases",
    tags=["Knowledge Bases & RAG Ingestion"],
    dependencies=[Depends(ensure_local_development_only)],
)

rag_router = APIRouter(
    prefix="/ai/rag",
    tags=["RAG Search & Grounded QA"],
    dependencies=[Depends(ensure_local_development_only)],
)


def _to_kb_view(kb: KnowledgeBase) -> KnowledgeBaseView:
    return KnowledgeBaseView(
        id=str(kb.id),
        slug=kb.slug,
        name=kb.name,
        description=kb.description,
        workspace_scope=kb.workspace_scope,
        embedding_model=kb.embedding_model,
        embedding_dimension=kb.embedding_dimension,
        created_at=kb.created_at,
        updated_at=kb.updated_at,
    )


def _to_doc_view(doc: KnowledgeDocument) -> KnowledgeDocumentView:
    return KnowledgeDocumentView(
        id=str(doc.id),
        knowledge_base_id=str(doc.knowledge_base_id),
        title=doc.title,
        filename=doc.filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        sha256_hash=doc.sha256_hash,
        status=doc.status,
        error_message=doc.error_message,
        embedding_model=doc.embedding_model,
        embedding_dimension=doc.embedding_dimension,
        chunk_count=doc.chunk_count,
        source_metadata=dict(doc.source_metadata or {}),
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def get_embedding_service() -> EmbeddingService:
    """FastAPI dependency returning active EmbeddingService (easily overridable in tests)."""
    return EmbeddingService()


def get_ingestion_service(
    db: Session = Depends(get_db),
    emb: EmbeddingService = Depends(get_embedding_service),
) -> IngestionService:
    return IngestionService(store=PGVectorStore(db=db), embedding_service=emb)


def get_rag_service(
    db: Session = Depends(get_db),
    emb: EmbeddingService = Depends(get_embedding_service),
) -> RAGService:
    store = PGVectorStore(db=db)
    retriever = RAGRetriever(store=store, embedding_service=emb)
    return RAGService(retriever=retriever, model_factory=LangChainModelFactory())


@knowledge_bases_router.post(
    "",
    response_model=KnowledgeBaseView,
    status_code=status.HTTP_201_CREATED,
    summary="Create a workspace-scoped RAG knowledge base (Dev only)",
)
def create_knowledge_base(
    payload: KnowledgeBaseCreateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> KnowledgeBaseView:
    store = PGVectorStore(db=db)
    try:
        kb = store.create_knowledge_base(
            slug=payload.slug,
            name=payload.name,
            description=payload.description,
            embedding_model=settings.RAG_EMBEDDING_MODEL,
            embedding_dimension=settings.RAG_EMBEDDING_DIMENSION,
        )
    except RAGStoreError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    return _to_kb_view(kb)


@knowledge_bases_router.get(
    "",
    response_model=KnowledgeBaseListResponse,
    status_code=status.HTTP_200_OK,
    summary="List active knowledge bases in local dev workspace (Dev only)",
)
def list_knowledge_bases(db: Session = Depends(get_db)) -> KnowledgeBaseListResponse:
    kbs = PGVectorStore(db=db).list_knowledge_bases()
    return KnowledgeBaseListResponse(
        total=len(kbs),
        knowledge_bases=[_to_kb_view(kb) for kb in kbs],
    )


@knowledge_bases_router.post(
    "/{kb_id}/documents",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload, validate, chunk, embed, and index a business document (Dev only)",
)
async def upload_document(
    kb_id: str,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    allow_duplicate: bool = Form(default=False),
    ingestion: IngestionService = Depends(get_ingestion_service),
) -> DocumentUploadResponse:
    raw_bytes = await file.read()
    try:
        outcome = await ingestion.ingest_document(
            knowledge_base_identifier=kb_id,
            filename=file.filename or "document.txt",
            raw_bytes=raw_bytes,
            title=title,
            allow_duplicate=allow_duplicate,
        )
    except (RAGStoreError, RAGDocumentValidationError, EmbeddingServiceError) as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    except RAGExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "DOCUMENT_EXTRACTION_ERROR", "message": str(exc)},
        ) from exc

    return DocumentUploadResponse(
        duplicate_skipped=outcome.duplicate_skipped,
        job_id=outcome.job_id,
        chunks_created=outcome.chunks_created,
        embedding_latency_ms=outcome.embedding_latency_ms,
        document=_to_doc_view(outcome.document),
    )


@knowledge_bases_router.get(
    "/{kb_id}/documents",
    response_model=DocumentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List active indexed documents inside a knowledge base (Dev only)",
)
def list_documents(kb_id: str, db: Session = Depends(get_db)) -> DocumentListResponse:
    store = PGVectorStore(db=db)
    try:
        kb = store.resolve_knowledge_base(kb_id)
    except RAGStoreError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    docs = store.list_documents(knowledge_base_id=kb.id)
    return DocumentListResponse(
        knowledge_base_id=str(kb.id),
        total=len(docs),
        documents=[_to_doc_view(d) for d in docs],
    )


@knowledge_bases_router.post(
    "/{kb_id}/documents/{document_id}/reindex",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_200_OK,
    summary="Re-chunk and re-embed an indexed document cleanly (Dev only)",
)
async def reindex_document(
    kb_id: str,
    document_id: str,
    ingestion: IngestionService = Depends(get_ingestion_service),
) -> DocumentUploadResponse:
    try:
        outcome = await ingestion.reindex_document(
            knowledge_base_identifier=kb_id,
            document_id=document_id,
        )
    except (RAGStoreError, EmbeddingServiceError) as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return DocumentUploadResponse(
        duplicate_skipped=False,
        job_id=outcome.job_id,
        chunks_created=outcome.chunks_created,
        embedding_latency_ms=outcome.embedding_latency_ms,
        document=_to_doc_view(outcome.document),
    )


@knowledge_bases_router.delete(
    "/{kb_id}/documents/{document_id}",
    response_model=DocumentDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a document and purge all associated chunks and embeddings (Dev only)",
)
def delete_document(
    kb_id: str,
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentDeleteResponse:
    store = PGVectorStore(db=db)
    try:
        kb = store.resolve_knowledge_base(kb_id)
        doc = store.delete_document(knowledge_base_id=kb.id, document_id=document_id)
    except RAGStoreError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    return DocumentDeleteResponse(document_id=str(doc.id), deleted=True)


@rag_router.post(
    "/search",
    response_model=RAGSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Run semantic or hybrid (Vector + PostgreSQL FTS RRF) document search (Dev only)",
)
async def search_knowledge_base(
    payload: RAGSearchRequest,
    rag: RAGService = Depends(get_rag_service),
) -> RAGSearchResponse:
    try:
        res = await rag.search(
            knowledge_base_identifier=payload.knowledge_base_id,
            query=payload.query,
            top_k=payload.top_k,
            similarity_threshold=payload.similarity_threshold,
            use_hybrid=payload.use_hybrid,
            metadata_filters=payload.metadata_filters,
        )
    except (RAGStoreError, EmbeddingServiceError) as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return RAGSearchResponse(
        knowledge_base_id=res.knowledge_base_id,
        knowledge_base_slug=res.knowledge_base_slug,
        mode=res.mode,
        embedding_model=res.embedding_model,
        embedding_dimension=res.embedding_dimension,
        embedding_latency_ms=res.embedding_latency_ms,
        retrieval_latency_ms=res.retrieval_latency_ms,
        total_results=len(res.chunks),
        results=[
            RetrievedChunkView(
                chunk_id=c.chunk_id,
                document_id=c.document_id,
                document_title=c.document_title,
                filename=c.filename,
                file_type=c.file_type,
                chunk_index=c.chunk_index,
                content=c.content,
                page_number=c.page_number,
                section_heading=c.section_heading,
                row_reference=c.row_reference,
                retrieval_score=c.retrieval_score,
                cosine_similarity=c.cosine_similarity,
                fts_score=c.fts_score,
                rrf_score=c.rrf_score,
                retrieval_sources=c.retrieval_sources,
            )
            for c in res.chunks
        ],
    )


@rag_router.post(
    "/query",
    response_model=RAGQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate a grounded answer with verified document citations from RAG (Dev only)",
)
async def query_knowledge_base(
    payload: RAGQueryRequest,
    rag: RAGService = Depends(get_rag_service),
) -> RAGQueryResponse:
    try:
        res = await rag.query(
            knowledge_base_identifier=payload.knowledge_base_id,
            question=payload.question,
            top_k=payload.top_k,
            similarity_threshold=payload.similarity_threshold,
            use_hybrid=payload.use_hybrid,
            metadata_filters=payload.metadata_filters,
            conversation_context=payload.conversation_context,
        )
    except (RAGStoreError, EmbeddingServiceError, LLMError) as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return RAGQueryResponse(
        knowledge_base_id=res.knowledge_base_id,
        knowledge_base_slug=res.knowledge_base_slug,
        question=res.question,
        answer=res.answer,
        missing_evidence=res.missing_evidence,
        missing_details=res.missing_details,
        citations=[
            CitationView(
                source_id=c.source_id,
                document_id=c.document_id,
                document_title=c.document_title,
                filename=c.filename,
                page_number=c.page_number,
                section_heading=c.section_heading,
                row_reference=c.row_reference,
                similarity_score=c.similarity_score,
                retrieval_score=c.retrieval_score,
                snippet=c.snippet,
            )
            for c in res.citations
        ],
        mode=res.mode,
        embedding_model=res.embedding_model,
        embedding_dimension=res.embedding_dimension,
        embedding_latency_ms=res.embedding_latency_ms,
        retrieval_latency_ms=res.retrieval_latency_ms,
        generation_latency_ms=res.generation_latency_ms,
        context_tokens=res.context_tokens,
        input_tokens=res.input_tokens,
        output_tokens=res.output_tokens,
        total_tokens=res.total_tokens,
    )
