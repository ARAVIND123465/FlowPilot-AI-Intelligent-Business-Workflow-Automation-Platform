from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "FlowPilot AI API"
    APP_VERSION: str = "0.1.0"
    APP_DESCRIPTION: str = (
        "Backend API for FlowPilot AI — Intelligent Business Workflow Automation Platform."
    )
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    FRONTEND_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # PostgreSQL configuration (loaded from environment / .env)
    DATABASE_URL: str | None = None
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_ECHO: bool = False

    # LLM configuration (loaded from environment / .env; never hardcode keys)
    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str | None = None
    LLM_MODEL: str = "gemini-2.5-flash"
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_OUTPUT_TOKENS: int = 1024
    LLM_TIMEOUT_SECONDS: float = 30.0
    MAX_TOOL_CALL_ROUNDS: int = 3
    MAX_TOOL_CALLS_PER_REQUEST: int = 5
    AGENT_MAX_ITERATIONS: int = 5
    AGENT_MAX_TOOL_CALLS: int = 5
    AGENT_MAX_LLM_CALLS: int = 8
    AGENT_TIMEOUT_SECONDS: float = 90.0
    AGENT_RECURSION_LIMIT: int = 25

    # Workflow Planning Engine Limits (Task 9)
    WORKFLOW_MAX_STEPS: int = 25
    WORKFLOW_MAX_DEPENDENCIES: int = 100
    WORKFLOW_MAX_CONDITIONS: int = 20
    WORKFLOW_MAX_PARALLEL_GROUP_SIZE: int = 5
    WORKFLOW_PLANNING_TIMEOUT_SECONDS: float = 60.0

    # Agent Memory & Context Limits (Task 10)
    MEMORY_MAX_MESSAGES: int = 20
    MEMORY_MAX_CONTEXT_TOKENS: int = 6000
    MEMORY_SUMMARIZATION_THRESHOLD: int = 15
    MEMORY_CHECKPOINTER_BACKEND: str = "memory"

    # Retrieval-Augmented Generation Limits (Task 11)
    RAG_EMBEDDING_PROVIDER: str = "gemini"
    RAG_EMBEDDING_MODEL: str = "gemini-embedding-001"
    RAG_EMBEDDING_DIMENSION: int = 768
    RAG_CHUNK_SIZE: int = 800
    RAG_CHUNK_OVERLAP: int = 120
    RAG_CHUNK_UNIT: str = "characters"
    RAG_TOP_K: int = 5
    RAG_SIMILARITY_THRESHOLD: float = 0.35
    RAG_MAX_FILE_SIZE_BYTES: int = 10485760
    RAG_MAX_CONTEXT_TOKENS: int = 3000
    RAG_ENABLE_HYBRID_DEFAULT: bool = True

    # Workflow Execution Engine & Background Worker Limits (Task 12)
    WORKFLOW_MAX_RETRIES: int = 3
    WORKFLOW_STEP_TIMEOUT_SECONDS: float = 60.0
    WORKFLOW_EXECUTION_TIMEOUT_SECONDS: float = 300.0
    WORKFLOW_MAX_CONCURRENCY: int = 5
    WORKFLOW_EXECUTION_MODE: str = "local"
    EXTERNAL_EXECUTION_ENABLED: bool = False
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    LOCAL_EXECUTION_SANDBOX_DIR: str = "sample_data"

    # AI Evaluation, Observability & Cost Limits (Task 13)
    OBSERVABILITY_LOG_LEVEL: str = "INFO"
    OBSERVABILITY_RETENTION_DAYS: int = 30
    EXTERNAL_TRACING_ENABLED: bool = False
    EVALUATION_MAX_CASES_PER_LIVE_RUN: int = 15
    PRICING_EFFECTIVE_DATE: str = "2026-12-01"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("FRONTEND_ORIGINS", mode="before")
    @classmethod
    def parse_frontend_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def normalized_database_url(self) -> str | None:
        """Ensure PostgreSQL URLs use the psycopg v3 SQLAlchemy driver."""
        if not self.DATABASE_URL:
            return None
        url = self.DATABASE_URL.strip()
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
