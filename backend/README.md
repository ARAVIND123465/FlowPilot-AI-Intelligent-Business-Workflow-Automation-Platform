# FlowPilot AI Backend (FastAPI + PostgreSQL + AI + Celery)

Backend platform for **FlowPilot AI — Intelligent Business Workflow Automation Platform**.

See [docs/architecture.md](docs/architecture.md) for Mermaid architecture diagrams, RAG/Memory/Execution flows, and deployment prerequisites.

---

## 1. Technology Stack
- **API Framework:** FastAPI + Pydantic v2 + SQLAlchemy 2.x + Alembic
- **Database & Vector Search:** PostgreSQL 16 (`pgvector/pgvector:pg16` with `vector` extension)
- **Async Background Queue:** Redis 7 + Celery 5
- **AI / Agents:** Google Gen AI SDK (`google-genai`), Gemini LLM (`gemini-2.5-flash`), Google Embeddings (`gemini-embedding-001`), LangChain (`langchain-core`, `langchain-google-genai`, `langchain-text-splitters`), LangGraph (`StateGraph`, `langgraph-checkpoint-postgres`)

---

## 2. Local Setup & Installation

### A. Infrastructure Containers (PostgreSQL pgvector + Redis)
```bash
docker run -d --name aipaw-postgres \
  -e POSTGRES_DB=aipaw_db \
  -e POSTGRES_USER=aipaw_user \
  -e POSTGRES_PASSWORD=aipaw_dev_password \
  -p 5433:5432 -v aipaw_pgdata:/var/lib/postgresql/data pgvector/pgvector:pg16

docker run -d --name aipaw-redis \
  -p 6379:6379 redis:7-alpine --appendonly yes
```

### B. Python Virtual Environment & Migrations
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Set real GEMINI_API_KEY and DATABASE_URL locally
alembic upgrade head
```

> Never commit `backend/.env`. Keep `EXTERNAL_EXECUTION_ENABLED=false` and `ENVIRONMENT=development` during local development.

---

## 3. Running Services
- **FastAPI Server:**
  ```bash
  cd backend && .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
  ```
- **Celery Background Worker:**
  ```bash
  cd backend && .venv/bin/celery -A app.execution.workers.celery_app:celery_app worker --loglevel=info
  ```
- **Swagger Documentation:** `http://127.0.0.1:8000/docs`

---

## 4. Core API Endpoints (`/api/v1`, Local Development Only)
- **System:** `GET /`, `GET /health`, `GET /health/db`
- **LLM & AI Core:** `POST /api/v1/llm/generate`, `POST /api/v1/ai/structured-plan`, `POST /api/v1/ai/classify-intent`, `GET /api/v1/ai/tools`, `POST /api/v1/ai/agent/run`
- **Workflow Planning:** `POST /api/v1/ai/workflows/plan`, `POST /api/v1/ai/workflows/validate`, `POST /api/v1/ai/workflows/visualize`
- **Memory & Conversations:** `POST /api/v1/ai/conversations`, `POST /api/v1/ai/conversations/{id}/message`, `POST /api/v1/ai/conversations/{id}/workflow`, `DELETE /api/v1/ai/conversations/{id}`
- **Knowledge Bases & RAG:** `POST /api/v1/knowledge-bases`, `POST /api/v1/knowledge-bases/{kb_id}/documents`, `POST /api/v1/ai/rag/search`, `POST /api/v1/ai/rag/query`
- **Execution Engine:** `POST /api/v1/workflows`, `POST /api/v1/workflows/{workflow_id}/execute`, `GET /api/v1/executions/{execution_id}`, `GET /api/v1/executions/{execution_id}/steps`, `GET /api/v1/executions/{execution_id}/events`, `POST /api/v1/executions/{execution_id}/cancel`
- **Evaluation & Observability:** `GET /api/v1/monitoring/health`, `GET /api/v1/monitoring/metrics`, `GET /api/v1/monitoring/usage`, `GET /api/v1/monitoring/performance`, `POST /api/v1/evaluations/run`, `GET /api/v1/evaluations/{evaluation_id}`, `GET /api/v1/evaluations/{evaluation_id}/report`

---

## 5. Testing & Evaluation Commands
- **Run Complete Mocked Unit & Integration Test Suite:**
  ```bash
  cd backend && .venv/bin/python3 -m unittest discover -s tests -q
  ```
- **Run Repeatable Offline Evaluation Suite (110 Cases, Zero Cost):**
  ```bash
  cd backend && .venv/bin/python3 -m app.ai.evaluation.runner --mode mocked --module all
  ```
- **Run Capped Live Gemini Evaluation Suite (Explicit Opt-In):**
  ```bash
  cd backend && .venv/bin/python3 -m app.ai.evaluation.runner --mode live --live-opt-in --module intent
  ```

---

## 6. Security Limitations & Production Prerequisites
Before enabling live external connectors or exposing FlowPilot AI beyond localhost:
1. Implement user authentication (JWT) and workspace RBAC.
2. Enforce authenticated multi-tenant isolation across every DB query.
3. Build encrypted per-tenant OAuth token vaulting.
4. Expose authenticated approval-granting endpoints bound to approver identity.
5. Add API rate limiting, automated log/metric retention jobs, scheduled `pg_dump` backups, TLS ingress, and penetration testing.
