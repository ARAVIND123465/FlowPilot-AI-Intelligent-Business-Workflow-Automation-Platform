import uuid
from typing import Any

from app.ai.agents.graph import compile_flowpilot_agent_graph
from app.ai.agents.service import BusinessAgentService
from app.ai.agents.state import create_initial_state
from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.ai.memory.checkpoint import CheckpointAdapter
from app.ai.memory.context_builder import BuiltConversationContext, ContextBuilder
from app.ai.memory.long_term import LongTermMemoryManager, LongTermMemoryType
from app.ai.memory.policies import MemorySecurityError, redact_secret_text
from app.ai.memory.repository import MemoryRepository
from app.ai.memory.short_term import ShortTermMemorySnapshot, ShortTermMemoryStore
from app.ai.memory.summarizer import ConversationSummarizer
from app.ai.workflow_planner import WorkflowPlanner
from app.core.config import Settings, get_settings
from app.schemas.agent import AgentRunResponse
from app.schemas.workflow import (
    DecomposedTask,
    DetailedWorkflowPlan,
    WorkflowCondition,
    WorkflowPlanDraftInput,
)


def _apply_checkpointer(compiled_graph: Any, checkpointer: Any) -> Any:
    """Attach a LangGraph checkpointer cleanly without recompiling graph topology."""
    return compiled_graph.copy(update={"checkpointer": checkpointer})


class ConversationMemoryManager:
    """High-level manager uniting short-term state, long-term memory, checkpoints, and workflows."""

    def __init__(
        self,
        *,
        repository: MemoryRepository,
        checkpoint_adapter: CheckpointAdapter | None = None,
        model_factory: LangChainModelFactory | None = None,
        settings: Settings | None = None,
        agent_service: BusinessAgentService | None = None,
        workflow_planner: WorkflowPlanner | None = None,
    ) -> None:
        self._repo = repository
        self._settings = settings or get_settings()
        self._checkpoints = checkpoint_adapter or CheckpointAdapter(settings=self._settings)
        self._factory = model_factory or LangChainModelFactory()
        self._summarizer = ConversationSummarizer(model_factory=self._factory)
        self._agent_service = agent_service or BusinessAgentService(
            settings=self._settings,
            model_factory=self._factory,
        )
        self._planner = workflow_planner or WorkflowPlanner(
            model_factory=self._factory,
            settings=self._settings,
        )

    def create_conversation(
        self,
        *,
        title: str = "New Workflow Conversation",
        workspace_scope: str = "local_dev_workspace",
    ) -> dict[str, Any]:
        return self._repo.create_conversation(title=title, workspace_scope=workspace_scope)

    def get_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> dict[str, Any] | None:
        return self._repo.get_conversation(conversation_id, workspace_scope=workspace_scope)

    def list_messages(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> list[dict[str, Any]]:
        return self._repo.list_messages(conversation_id, workspace_scope=workspace_scope)

    def save_long_term_memory(
        self,
        *,
        memory_type: LongTermMemoryType,
        memory_key: str,
        memory_value: dict[str, Any],
        confirmed: bool = True,
        workspace_scope: str = "local_dev_workspace",
    ) -> dict[str, Any]:
        record = LongTermMemoryManager.validate_entry(
            memory_type=memory_type,
            memory_key=memory_key,
            memory_value=memory_value,
            confirmed=confirmed,
            workspace_scope=workspace_scope,
        )
        return self._repo.upsert_memory(
            conversation_id=None,
            workspace_scope=record.workspace_scope,
            memory_scope="long_term",
            memory_type=record.memory_type.value,
            memory_key=record.memory_key,
            memory_value=record.memory_value,
            confirmed=True,
        )

    async def reset_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> bool:
        conv = self._repo.get_conversation(conversation_id, workspace_scope=workspace_scope)
        if conv is None:
            return False
        await self._checkpoints.delete_thread(conv["thread_id"])
        return self._repo.reset_conversation(conversation_id, workspace_scope=workspace_scope)

    async def delete_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        workspace_scope: str = "local_dev_workspace",
    ) -> bool:
        thread_id = self._repo.delete_conversation(conversation_id, workspace_scope=workspace_scope)
        if thread_id is None:
            return False
        await self._checkpoints.delete_thread(thread_id)
        return True

    def update_workflow_context(
        self,
        *,
        conversation_id: uuid.UUID,
        add_steps: list[DecomposedTask] | None = None,
        remove_step_ids: list[str] | None = None,
        update_parameters: dict[str, dict[str, Any]] | None = None,
        revise_conditions: list[WorkflowCondition] | None = None,
        workspace_scope: str = "local_dev_workspace",
    ) -> tuple[DetailedWorkflowPlan, bool]:
        """Modify active workflow draft, revalidate DAG/policies, and invalidate prior approvals."""
        conv = self._repo.get_conversation(conversation_id, workspace_scope=workspace_scope)
        if conv is None:
            raise MemorySecurityError("Conversation not found.")

        existing_draft = conv.get("workflow_draft") or {
            "workflow_name": conv.get("title") or "Conversation Workflow Draft",
            "workflow_description": conv.get("current_objective") or "Incremental workflow draft.",
            "business_objective": conv.get("current_objective") or "Incremental workflow draft.",
            "steps": [],
            "data_mappings": [],
            "conditional_branches": [],
            "missing_information": [],
        }

        tasks = [
            DecomposedTask(
                step_id=s["step_id"],
                step_name=s["step_name"],
                description=s["description"],
                tool=s["tool"],
                action=s["action"],
                parameters=dict(s.get("parameters", {})),
                explicit_depends_on=list(s.get("depends_on", [])),
                condition=WorkflowCondition.model_validate(s["condition"]) if s.get("condition") else None,
            )
            for s in existing_draft.get("steps", [])
        ]

        remove_set = set(remove_step_ids or [])
        if remove_set:
            tasks = [t for t in tasks if t.step_id not in remove_set]
            # Strip dangling explicit dependencies to removed steps before re-resolution
            tasks = [
                t.model_copy(update={"explicit_depends_on": [d for d in t.explicit_depends_on if d not in remove_set]})
                for t in tasks
            ]

        for extra_task in add_steps or []:
            if all(t.step_id != extra_task.step_id for t in tasks):
                tasks.append(extra_task)

        if update_parameters:
            updated_tasks: list[DecomposedTask] = []
            for t in tasks:
                if t.step_id in update_parameters:
                    merged_params = {**t.parameters, **update_parameters[t.step_id]}
                    updated_tasks.append(t.model_copy(update={"parameters": merged_params}))
                else:
                    updated_tasks.append(t)
            tasks = updated_tasks

        conditions = (
            list(revise_conditions)
            if revise_conditions is not None
            else [WorkflowCondition.model_validate(c) for c in existing_draft.get("conditional_branches", [])]
        )

        draft_input = WorkflowPlanDraftInput(
            workflow_id=existing_draft.get("workflow_id"),
            workflow_name=existing_draft.get("workflow_name", "Conversation Workflow Draft"),
            workflow_description=existing_draft.get("workflow_description", "Incremental workflow draft."),
            business_objective=existing_draft.get("business_objective", "Incremental workflow draft."),
            steps=tasks,
            conditional_branches=conditions,
        )
        validated = self._planner.validate_draft(draft_input)

        material_change = bool(add_steps or remove_step_ids or update_parameters or revise_conditions is not None)
        snapshot = ShortTermMemorySnapshot.model_validate(conv.get("short_term_state") or {})
        snapshot = snapshot.model_copy(update={"workflow_draft": validated.workflow.model_dump()})

        self._repo.update_conversation_state(
            conversation_id=conversation_id,
            short_term_state=snapshot.model_dump(),
            workflow_draft=validated.workflow.model_dump(),
        )
        return validated.workflow, material_change

    async def process_turn(
        self,
        *,
        conversation_id: uuid.UUID,
        instruction: str,
        workspace_scope: str = "local_dev_workspace",
    ) -> dict[str, Any]:
        """Run one multi-turn conversation message through context builder, checkpointer, and agent."""
        conv = self._repo.get_conversation(conversation_id, workspace_scope=workspace_scope)
        if conv is None:
            raise MemorySecurityError("Conversation not found.")

        safe_instr = redact_secret_text(instruction)
        snapshot = ShortTermMemorySnapshot.model_validate(conv.get("short_term_state") or {})

        # 1. Merge clarification responses into short-term working memory
        snapshot, newly_resolved = ShortTermMemoryStore.merge_clarification_answer(snapshot, safe_instr)

        # 2. Load message history & summarize if threshold reached
        history = self._repo.list_messages(conversation_id, workspace_scope=workspace_scope)
        latest_summary_rec = self._repo.get_latest_summary(conversation_id)
        summary_text = latest_summary_rec["summary_text"] if latest_summary_rec else None

        if self._summarizer.should_summarize(
            history,
            summarization_threshold=self._settings.MEMORY_SUMMARIZATION_THRESHOLD,
            max_context_tokens=self._settings.MEMORY_MAX_CONTEXT_TOKENS,
        ):
            summary_text, facts = await self._summarizer.summarize(
                messages=history,
                current_objective=snapshot.current_objective,
                confirmed_parameters=snapshot.confirmed_parameters,
                pending_clarifications=snapshot.pending_clarifications,
                selected_tools=snapshot.selected_tools,
            )
            last_seq = history[-1]["sequence_number"] if history else 0
            self._repo.save_summary(
                conversation_id=conversation_id,
                summary_text=summary_text,
                summarized_up_to_sequence=last_seq,
                preserved_facts=facts,
            )

        # 3. Persist user turn cleanly
        self._repo.append_message(
            conversation_id=conversation_id,
            role="user",
            content=safe_instr,
            metadata={"resolved_clarifications": newly_resolved},
        )

        # 4. Build token-budgeted context combining system rules, summary, history, and confirmed state
        long_term_entries = self._repo.list_long_term_memories(workspace_scope=workspace_scope)
        ctx: BuiltConversationContext = ContextBuilder.build(
            current_instruction=safe_instr,
            messages=history,
            snapshot=snapshot,
            summary_text=summary_text,
            long_term_entries=long_term_entries,
            max_messages=self._settings.MEMORY_MAX_MESSAGES,
            max_context_tokens=self._settings.MEMORY_MAX_CONTEXT_TOKENS,
        )

        # 5. Invoke compiled LangGraph agent bound to thread_id & configured checkpointer
        req_id = f"mem_{uuid.uuid4().hex[:10]}"
        init_state = create_initial_state(
            request_id=req_id,
            instruction=ctx.effective_instruction,
            max_iterations=self._settings.AGENT_MAX_ITERATIONS,
            max_tool_calls=self._settings.AGENT_MAX_TOOL_CALLS,
            max_llm_calls=self._settings.AGENT_MAX_LLM_CALLS,
        )

        async with self._checkpoints.open_checkpointer() as saver:
            checkpointed_graph = _apply_checkpointer(self._agent_service.compiled_graph, saver)
            final_state = await checkpointed_graph.ainvoke(
                init_state,
                config={
                    "configurable": {"thread_id": conv["thread_id"]},
                    "recursion_limit": self._settings.AGENT_RECURSION_LIMIT,
                },
            )

        agent_response: AgentRunResponse = self._agent_service._format_response(
            final_state,
            start_time=0.0,
        )
        # Recompute clean non-negative turn latency
        agent_response = agent_response.model_copy(
            update={
                "metadata": agent_response.metadata.model_copy(
                    update={"total_latency_ms": sum(t.duration_ms for t in agent_response.metadata.node_traces)}
                )
            }
        )

        # 6. Merge agent outcome into short-term memory & persist assistant response
        snapshot = ShortTermMemoryStore.merge_agent_outcome(
            snapshot,
            business_objective=agent_response.business_objective,
            selected_tools=agent_response.selected_tools,
            missing_information=agent_response.missing_information,
            clarification_questions=agent_response.clarification_questions,
            simulated_results=[tc.model_dump() for tc in agent_response.tool_calls],
        )

        # Also promote newly extracted verified-format parameters into short-term entities
        if final_state.get("extracted_entities"):
            snapshot = snapshot.model_copy(
                update={"extracted_entities": final_state["extracted_entities"]}
            )

        self._repo.append_message(
            conversation_id=conversation_id,
            role="assistant",
            content=agent_response.response,
            metadata={
                "status": agent_response.status.value,
                "intent": agent_response.intent.value,
                "selected_tools": agent_response.selected_tools,
            },
        )
        updated_conv = self._repo.update_conversation_state(
            conversation_id=conversation_id,
            current_objective=snapshot.current_objective,
            short_term_state=snapshot.model_dump(),
            status=agent_response.status.value,
        )
        checkpoint_meta = await self._checkpoints.get_thread_checkpoint(conv["thread_id"])

        return {
            "conversation": updated_conv,
            "context_stats": {
                "estimated_tokens": ctx.estimated_tokens,
                "included_messages": len(ctx.included_messages),
                "trimmed_message_count": ctx.trimmed_message_count,
                "was_trimmed": ctx.was_trimmed,
                "summary_present": summary_text is not None,
                "resolved_clarifications": newly_resolved,
                "checkpointer_backend": self._checkpoints.backend_name,
                "checkpoint_id": checkpoint_meta.get("checkpoint_id") if checkpoint_meta else None,
            },
            "short_term_memory": snapshot,
            "agent_response": agent_response,
        }
