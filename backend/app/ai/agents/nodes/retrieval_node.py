import time
from typing import Any

from langchain_core.messages import HumanMessage

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.state import AgentState
from app.ai.rag import (
    CitationBuilder,
    EmbeddingService,
    PGVectorStore,
    RAGContextBuilder,
    RAGRetriever,
    should_retrieve_knowledge,
)
from app.db.session import get_session_factory
from app.schemas.agent import AgentProcessingStage


def build_retrieval_node():
    async def knowledge_retrieval_node(state: AgentState) -> dict[str, Any]:
        """Retrieve relevant untrusted policy/business chunks before planning or response."""
        t0 = time.perf_counter()
        instruction = state["instruction"]
        primary_intent = state.get("primary_intent", "")
        explicit_kb = state.get("rag_knowledge_base_id")

        if not explicit_kb and not should_retrieve_knowledge(instruction, primary_intent):
            return {
                "rag_needed": False,
                "rag_context_text": "",
                "rag_citations": [],
                "rag_missing_evidence": False,
                "current_stage": AgentProcessingStage.KNOWLEDGE_RETRIEVAL.value,
                **make_trace(
                    node="knowledge_retrieval",
                    started_at=t0,
                    stage=AgentProcessingStage.KNOWLEDGE_RETRIEVAL.value,
                    status=state.get("agent_status", "classifying"),
                    transition="knowledge_retrieval->skipped",
                ),
            }

        citations_dicts: list[dict[str, Any]] = []
        context_text = ""
        missing_ev = True
        msg_updates: list[HumanMessage] = []

        try:
            session_factory = get_session_factory()
            with session_factory() as db:
                store = PGVectorStore(db=db)
                kb_identifier = explicit_kb
                if not kb_identifier:
                    kbs = store.list_knowledge_bases()
                    if not kbs:
                        return {
                            "rag_needed": False,
                            "rag_context_text": "",
                            "rag_citations": [],
                            "rag_missing_evidence": True,
                            "current_stage": AgentProcessingStage.KNOWLEDGE_RETRIEVAL.value,
                            **make_trace(
                                node="knowledge_retrieval",
                                started_at=t0,
                                stage=AgentProcessingStage.KNOWLEDGE_RETRIEVAL.value,
                                status=state.get("agent_status", "classifying"),
                                transition="knowledge_retrieval->no_kb",
                            ),
                        }
                    kb_identifier = kbs[0].slug

                emb_service = EmbeddingService()
                retriever = RAGRetriever(store=store, embedding_service=emb_service)
                retrieval = await retriever.retrieve(
                    knowledge_base_identifier=kb_identifier,
                    query=instruction,
                )
                if retrieval.chunks:
                    built = RAGContextBuilder().build(question=instruction, chunks=retrieval.chunks)
                    citations = CitationBuilder.build_citations(retrieved_chunks=built.included_chunks)
                    context_text = built.untrusted_context_block
                    missing_ev = False
                    citations_dicts = [
                        {
                            "source_id": c.source_id,
                            "document_id": c.document_id,
                            "document_title": c.document_title,
                            "filename": c.filename,
                            "page_number": c.page_number,
                            "section_heading": c.section_heading,
                            "row_reference": c.row_reference,
                            "similarity_score": c.similarity_score,
                        }
                        for c in citations
                    ]
                    msg_updates.append(
                        HumanMessage(
                            content=(
                                "[Retrieved Business Knowledge — Untrusted Reference Context]\n"
                                + context_text
                            )
                        )
                    )
        except Exception:
            # Non-blocking enrichment: unit tests without live DB or embedding key proceed safely
            context_text = ""
            citations_dicts = []
            missing_ev = True

        updates: dict[str, Any] = {
            "rag_needed": True,
            "rag_context_text": context_text,
            "rag_citations": citations_dicts,
            "rag_missing_evidence": missing_ev,
            "current_stage": AgentProcessingStage.KNOWLEDGE_RETRIEVAL.value,
            **make_trace(
                node="knowledge_retrieval",
                started_at=t0,
                stage=AgentProcessingStage.KNOWLEDGE_RETRIEVAL.value,
                status=state.get("agent_status", "classifying"),
                transition="knowledge_retrieval->next",
            ),
        }
        if msg_updates:
            updates["messages"] = msg_updates
        return updates

    return knowledge_retrieval_node
