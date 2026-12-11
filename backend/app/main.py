from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes.agent import router as agent_router
from app.api.routes.ai import router as ai_router
from app.api.routes.conversations import router as conversations_router
from app.api.routes.intent import router as intent_router
from app.api.routes.langchain import router as langchain_router
from app.api.routes.llm import router as llm_router
from app.api.routes.rag import knowledge_bases_router, rag_router
from app.api.routes.structured import router as structured_router
from app.api.routes.tool_calling import router as tool_calling_router
from app.api.routes.tools import router as tools_router
from app.api.routes.workflow_planner import router as workflow_planner_router
from app.core.config import get_settings
from app.db.session import get_db

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(llm_router, prefix="/api/v1")
app.include_router(ai_router, prefix="/api/v1")
app.include_router(structured_router, prefix="/api/v1")
app.include_router(intent_router, prefix="/api/v1")
app.include_router(tools_router, prefix="/api/v1")
app.include_router(tool_calling_router, prefix="/api/v1")
app.include_router(langchain_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(workflow_planner_router, prefix="/api/v1")
app.include_router(conversations_router, prefix="/api/v1")
app.include_router(knowledge_bases_router, prefix="/api/v1")
app.include_router(rag_router, prefix="/api/v1")


@app.get("/", tags=["System"])
def read_root() -> dict[str, str]:
    """Root endpoint returning basic API metadata."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["System"])
def health_check() -> dict[str, str]:
    """Health check endpoint indicating whether the API is operational."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/health/db", tags=["System"])
def database_health_check(db: Session = Depends(get_db)) -> JSONResponse:
    """Verify PostgreSQL connectivity with a simple SELECT 1 query."""
    try:
        db.execute(text("SELECT 1"))
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "ok",
                "database": "reachable",
            },
        )
    except SQLAlchemyError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "error",
                "database": "unavailable",
                "detail": "Database connection failed.",
            },
        )
