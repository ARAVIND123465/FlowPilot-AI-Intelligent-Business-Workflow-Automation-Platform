# FlowPilot AI — System Architecture Documentation

## 1. Platform Overview
**FlowPilot AI** is an AI-powered business workflow automation platform built with React, TypeScript, FastAPI, PostgreSQL (`pgvector`), Redis, Celery, Google Gemini (`google-genai`), LangChain, and LangGraph.

All external integrations (`Google Sheets`, `Gmail`, `Slack`, `Google Drive`) currently operate in **simulated / approval-gated mode** (`EXTERNAL_EXECUTION_ENABLED=false`) until authentication, authorization, tenant isolation, and encrypted OAuth vaults are built.

---

## 2. End-to-End Platform Architecture

```mermaid
flowchart TB
    UI["React + TypeScript Frontend (Vite, Port 5173)"] -->|"Axios JSON + X-Correlation-ID"| API["FastAPI Backend (/api/v1, Port 8000)"]

    subgraph AI["AI Orchestration Layer"]
        LG["LangGraph Business Agent (StateGraph)"]
        INT["IntentClassifier + IntentRouter"]
        RAG["RAG Pipeline (PGVector + FTS RRF)"]
        PLAN["WorkflowPlanner (DAG + Policies)"]
        MEM["ConversationMemoryManager"]
        EVAL["Evaluation & Observability"]
    end

    subgraph EXEC["Deterministic Workflow Execution Engine"]
        ENG["WorkflowExecutionEngine"]
        HAND["Sandboxed Local CSV/Excel/Validation/Report Handlers"]
        SIM["Simulated External Handlers (Approval Gated)"]
        CEL["Celery Workers"]
    end

    API --> LG
    API --> PLAN
    API --> RAG
    API --> MEM
    API --> ENG
    API --> EVAL

    LG --> INT
    LG --> RAG
    LG --> MEM

    ENG --> HAND
    ENG --> SIM
    API -->|"Enqueue async job"| RED[("Redis Broker & Backend")]
    RED --> CEL
    CEL --> ENG

    RAG --> PG[("PostgreSQL 16 + pgvector")]
    MEM --> PG
    ENG --> PG
    EVAL --> PG
```

---

## 3. LangGraph Business Agent & RAG Retrieval Flow

```mermaid
flowchart LR
    START([START]) --> IN["input_validation"]
    IN --> IC["intent_classification"]
    IC -->|"unsupported"| UNSUP["unsupported_request"]
    IC -->|"clarification_required"| CLAR["clarification"]
    IC -->|"policy / knowledge needed"| KR["knowledge_retrieval (RAG)"]
    IC -->|"direct general question"| BA["business_assistance"]
    IC -->|"direct workflow tool task"| TD["tool_discovery"]

    KR -->|"general question"| BA
    KR -->|"workflow tool task"| TD

    TD --> REAS["reasoning"]
    REAS --> TS["tool_selection"]
    TS --> TV["tool_validation"]
    TV -->|"requires approval"| APP["approval_gate (Pause)"]
    TV -->|"safe simulated"| EX["simulated_execution"]
    EX --> REAS
    APP --> RESP["response"]
    BA --> RESP
    CLAR --> RESP
    UNSUP --> RESP
    RESP --> END([END])
```

---

## 4. Subsystems Summary
- **Memory Architecture:** `ConversationMemoryManager` unites short-term working parameters (`confirmed_parameters`, `pending_clarifications`, `workflow_draft`), Postgres `conversations` / `conversation_messages` / `conversation_summaries` / `agent_memory` (non-secret preferences only), LangGraph `InMemorySaver` / `AsyncPostgresSaver` checkpoints, and token-budgeted `ContextBuilder` (`MEMORY_MAX_MESSAGES=20`, `MEMORY_MAX_CONTEXT_TOKENS=6000`).
- **RAG Architecture:** Safe file validation (`pdf`, `txt`, `md`, `docx`, `csv`, `xlsx`; macros blocked) -> paragraph-aware `RecursiveCharacterTextSplitter` (`800` chars / `120` overlap) -> `gemini-embedding-001` (`768` dims) -> PostgreSQL `pgvector` exact cosine scan + PostgreSQL GIN full-text search fused via Reciprocal Rank Fusion (`hybrid_rrf`) -> untrusted context isolation + verified citation enforcement.
- **Execution Engine Architecture:** Freezes immutable `WorkflowVersion` snapshots, runs DAG waves up to `WORKFLOW_MAX_CONCURRENCY=5`, enforces sandboxed paths (`backend/sample_data/`), applies declarative typed conditions (zero `eval()`), guards steps via SHA-256 `action_digest` approvals and `idempotency_records`, retries idempotent transient errors with exponential backoff, and recovers interrupted worker runs via PostgreSQL state.
- **Evaluation & Observability:** Tracks safe JSON logs (scrubbing secrets), `contextvars` correlation IDs (`X-Correlation-ID`, `X-Request-ID`), provider-reported vs heuristic token counts, estimated USD costs (reference rates only), p50/p95/p99 latency distributions, and a 110-case `dev` + `held_out` regression dataset.
