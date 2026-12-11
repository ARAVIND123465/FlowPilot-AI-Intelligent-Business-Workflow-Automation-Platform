import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.ai.rag.config import RAGConfig
from app.core.config import Settings, get_settings


class EmbeddingServiceError(Exception):
    """Safe provider-independent embedding error (never leaks API credentials)."""

    def __init__(self, code: str, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class EmbeddingBatchResult:
    """Typed result containing normalized vectors and stamped model metadata."""

    vectors: list[list[float]]
    model: str
    dimension: int
    latency_ms: float


class EmbeddingProvider(ABC):
    """Provider-independent interface for document and query text embeddings."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Identifier of the configured embedding model."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimension produced by this provider."""

    @abstractmethod
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a batch of document chunks."""

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        """Generate an embedding vector for a search query."""


class GoogleGeminiEmbeddingProvider(EmbeddingProvider):
    """Google GenAI embedding adapter supporting batching, retries, and timeout limits."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        config: RAGConfig | None = None,
        max_retries: int = 2,
        batch_size: int = 20,
    ) -> None:
        self._settings = settings or get_settings()
        self._config = config or RAGConfig.from_settings(self._settings)
        self._max_retries = max_retries
        self._batch_size = max(1, min(batch_size, 50))
        self._client: genai.Client | None = None

    @property
    def model_name(self) -> str:
        return self._config.embedding_model

    @property
    def dimension(self) -> int:
        return self._config.embedding_dimension

    def _get_client(self) -> genai.Client:
        if not self._settings.GEMINI_API_KEY:
            raise EmbeddingServiceError(
                "EMBEDDING_API_KEY_MISSING",
                "GEMINI_API_KEY is not configured for embedding generation.",
                status_code=503,
            )
        if self._client is None:
            self._client = genai.Client(api_key=self._settings.GEMINI_API_KEY)
        return self._client

    def _embed_sync(self, contents: str | list[str], task_type: str) -> list[list[float]]:
        client = self._get_client()
        cfg = types.EmbedContentConfig(
            output_dimensionality=self.dimension,
            task_type=task_type,
        )
        response = client.models.embed_content(
            model=self.model_name,
            contents=contents,
            config=cfg,
        )
        embeddings = getattr(response, "embeddings", None) or []
        vectors: list[list[float]] = []
        for item in embeddings:
            vals = list(getattr(item, "values", []) or [])
            if len(vals) != self.dimension:
                raise EmbeddingServiceError(
                    "EMBEDDING_DIMENSION_MISMATCH",
                    f"Expected {self.dimension}-dim vector from {self.model_name}, got {len(vals)}.",
                    status_code=502,
                )
            vectors.append(vals)
        return vectors

    async def _embed_with_retry(self, contents: str | list[str], task_type: str) -> list[list[float]]:
        delay = 0.8
        for attempt in range(self._max_retries + 1):
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(self._embed_sync, contents, task_type),
                    timeout=self._config.llm_timeout_seconds,
                )
            except TimeoutError as exc:
                if attempt >= self._max_retries:
                    raise EmbeddingServiceError(
                        "EMBEDDING_TIMEOUT",
                        "Embedding request timed out before completing.",
                        status_code=504,
                    ) from exc
            except genai_errors.APIError as exc:
                code_num = getattr(exc, "code", 500)
                if code_num in {401, 403}:
                    raise EmbeddingServiceError(
                        "EMBEDDING_AUTH_ERROR",
                        "Embedding provider authentication failed.",
                        status_code=502,
                    ) from exc
                if code_num == 429 and attempt < self._max_retries:
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                if attempt >= self._max_retries:
                    raise EmbeddingServiceError(
                        "EMBEDDING_PROVIDER_ERROR",
                        "Embedding provider returned an upstream error.",
                        status_code=503 if code_num in {429, 503} else 502,
                    ) from exc
            except EmbeddingServiceError:
                raise
            except Exception as exc:
                if attempt >= self._max_retries:
                    raise EmbeddingServiceError(
                        "EMBEDDING_UNEXPECTED_ERROR",
                        "Unexpected error while generating embeddings.",
                        status_code=502,
                    ) from exc
            await asyncio.sleep(delay)
            delay *= 2
        raise EmbeddingServiceError("EMBEDDING_FAILED", "Embedding retries exhausted.", status_code=502)

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        all_vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors = await self._embed_with_retry(batch, "RETRIEVAL_DOCUMENT")
            if len(vectors) != len(batch):
                raise EmbeddingServiceError(
                    "EMBEDDING_COUNT_MISMATCH",
                    "Embedding provider returned fewer vectors than submitted chunks.",
                    status_code=502,
                )
            all_vectors.extend(vectors)
        return all_vectors

    async def embed_query(self, text: str) -> list[float]:
        cleaned = (text or "").strip()
        if not cleaned:
            raise EmbeddingServiceError("EMPTY_QUERY", "Query text cannot be empty.", status_code=400)
        vectors = await self._embed_with_retry(cleaned, "RETRIEVAL_QUERY")
        if not vectors:
            raise EmbeddingServiceError("EMPTY_EMBEDDING", "Provider returned an empty query vector.", status_code=502)
        return vectors[0]


class EmbeddingService:
    """Thin coordinating facade adding timing telemetry and dimension validation."""

    def __init__(self, provider: EmbeddingProvider | None = None) -> None:
        self.provider = provider or GoogleGeminiEmbeddingProvider()

    @property
    def model_name(self) -> str:
        return self.provider.model_name

    @property
    def dimension(self) -> int:
        return self.provider.dimension

    async def embed_documents(self, texts: list[str]) -> EmbeddingBatchResult:
        t0 = time.perf_counter()
        vectors = await self.provider.embed_documents(texts)
        for vec in vectors:
            if len(vec) != self.dimension:
                raise EmbeddingServiceError(
                    "EMBEDDING_DIMENSION_MISMATCH",
                    f"Vector dimension {len(vec)} does not match expected {self.dimension}.",
                    status_code=500,
                )
        return EmbeddingBatchResult(
            vectors=vectors,
            model=self.model_name,
            dimension=self.dimension,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    async def embed_query(self, text: str) -> tuple[list[float], float]:
        t0 = time.perf_counter()
        vec = await self.provider.embed_query(text)
        if len(vec) != self.dimension:
            raise EmbeddingServiceError(
                "EMBEDDING_DIMENSION_MISMATCH",
                f"Query vector dimension {len(vec)} does not match expected {self.dimension}.",
                status_code=500,
            )
        return vec, round((time.perf_counter() - t0) * 1000.0, 2)
