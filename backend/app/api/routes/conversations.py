from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.ai.agents import BusinessAgentService, get_business_agent_service
from app.ai.base import LLMError
from app.ai.memory import (
    CheckpointAdapter,
    ConversationMemoryManager,
    MemoryRepository,
    MemorySecurityError,
    ShortTermMemorySnapshot,
    validate_conversation_id,
)
from app.api.routes.llm import ensure_local_development_only
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.memory import (
    ConversationCreateRequest,
    ConversationCreateResponse,
    ConversationDeleteResponse,
    ConversationDetailResponse,
    ConversationMessageItem,
    ConversationMessagesResponse,
    ConversationSummaryView,
    ConversationTurnRequest,
    ConversationTurnResponse,
    LongTermMemoryCreateRequest,
    WorkflowContextUpdateRequest,
    WorkflowContextUpdateResponse,
)

router = APIRouter(
    prefix="/ai/conversations",
    tags=["AI Agent Memory & Conversations"],
    dependencies=[Depends(ensure_local_development_only)],
)


def get_memory_manager(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    agent_service: BusinessAgentService = Depends(get_business_agent_service),
) -> ConversationMemoryManager:
    """Provide request-scoped ConversationMemoryManager wired to PostgreSQL + LangGraph."""
    repo = MemoryRepository(db=db)
    checkpoint_adapter = CheckpointAdapter(settings=settings)
    return ConversationMemoryManager(
        repository=repo,
        checkpoint_adapter=checkpoint_adapter,
        settings=settings,
        agent_service=agent_service,
    )


def _to_summary_view(conv: dict) -> ConversationSummaryView:
    snapshot = ShortTermMemorySnapshot.model_validate(conv.get("short_term_state") or {})
    return ConversationSummaryView(
        conversation_id=str(conv["id"]),
        thread_id=conv["thread_id"],
        title=conv["title"],
        workspace_scope=conv["workspace_scope"],
        status=conv["status"],
        current_objective=conv.get("current_objective"),
        short_term_memory=snapshot,
        workflow_draft=conv.get("workflow_draft"),
        created_at=conv["created_at"],
        updated_at=conv["updated_at"],
    )


@router.post(
    "",
    response_model=ConversationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new isolated conversation with backend-generated UUID (Dev only)",
)
def create_conversation(
    payload: ConversationCreateRequest,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> ConversationCreateResponse:
    conv = manager.create_conversation(title=payload.title)
    return ConversationCreateResponse(conversation=_to_summary_view(conv))


@router.get(
    "/{conversation_id}",
    response_model=ConversationDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve conversation metadata, short-term memory, and checkpoint status (Dev only)",
)
async def get_conversation(
    conversation_id: str,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> ConversationDetailResponse:
    try:
        conv_uuid = validate_conversation_id(conversation_id)
    except MemorySecurityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_CONVERSATION_ID", "message": str(exc)},
        ) from exc

    conv = manager.get_conversation(conv_uuid)
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."},
        )

    latest_sum = manager._repo.get_latest_summary(conv_uuid)
    cp_state = await manager._checkpoints.get_thread_checkpoint(conv["thread_id"])
    return ConversationDetailResponse(
        conversation=_to_summary_view(conv),
        latest_summary=latest_sum["summary_text"] if latest_sum else None,
        checkpointer_backend=manager._checkpoints.backend_name,
        checkpoint_state=cp_state,
    )


@router.get(
    "/{conversation_id}/messages",
    response_model=ConversationMessagesResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve ordered message history for a conversation (Dev only)",
)
def list_conversation_messages(
    conversation_id: str,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> ConversationMessagesResponse:
    try:
        conv_uuid = validate_conversation_id(conversation_id)
    except MemorySecurityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_CONVERSATION_ID", "message": str(exc)},
        ) from exc

    if manager.get_conversation(conv_uuid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."},
        )

    msgs = manager.list_messages(conv_uuid)
    return ConversationMessagesResponse(
        conversation_id=str(conv_uuid),
        total=len(msgs),
        messages=[
            ConversationMessageItem(
                id=str(m["id"]),
                sequence_number=m["sequence_number"],
                role=m["role"],
                content=m["content"],
                metadata=m.get("metadata", {}),
                token_estimate=m.get("token_estimate", 0),
                created_at=m["created_at"],
            )
            for m in msgs
        ],
    )


@router.post(
    "/{conversation_id}/message",
    response_model=ConversationTurnResponse,
    status_code=status.HTTP_200_OK,
    summary="Continue a multi-turn conversation using LangGraph agent & memory (Dev only)",
)
async def continue_conversation(
    conversation_id: str,
    payload: ConversationTurnRequest,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> ConversationTurnResponse:
    try:
        conv_uuid = validate_conversation_id(conversation_id)
    except MemorySecurityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_CONVERSATION_ID", "message": str(exc)},
        ) from exc

    if manager.get_conversation(conv_uuid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."},
        )

    try:
        result = await manager.process_turn(
            conversation_id=conv_uuid,
            instruction=payload.instruction,
        )
    except MemorySecurityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "MEMORY_POLICY_VIOLATION", "message": str(exc)},
        ) from exc
    except LLMError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return ConversationTurnResponse(
        conversation=_to_summary_view(result["conversation"]),
        context_stats=result["context_stats"],
        agent_response=result["agent_response"],
    )


@router.post(
    "/{conversation_id}/workflow",
    response_model=WorkflowContextUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Update workflow draft context in conversation and revalidate DAG/approvals (Dev only)",
)
def update_conversation_workflow(
    conversation_id: str,
    payload: WorkflowContextUpdateRequest,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> WorkflowContextUpdateResponse:
    try:
        conv_uuid = validate_conversation_id(conversation_id)
        plan, invalidated = manager.update_workflow_context(
            conversation_id=conv_uuid,
            add_steps=payload.add_steps,
            remove_step_ids=payload.remove_step_ids,
            update_parameters=payload.update_parameters,
            revise_conditions=payload.revise_conditions,
        )
    except MemorySecurityError as exc:
        code = status.HTTP_404_NOT_FOUND if "not found" in str(exc).lower() else status.HTTP_422_UNPROCESSABLE_ENTITY
        raise HTTPException(status_code=code, detail={"code": "MEMORY_ERROR", "message": str(exc)}) from exc

    return WorkflowContextUpdateResponse(approvals_invalidated=invalidated, workflow=plan)


@router.post(
    "/{conversation_id}/reset",
    status_code=status.HTTP_200_OK,
    summary="Reset conversation messages, draft state, and checkpoint history (Dev only)",
)
async def reset_conversation(
    conversation_id: str,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> dict[str, str]:
    try:
        conv_uuid = validate_conversation_id(conversation_id)
    except MemorySecurityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_CONVERSATION_ID", "message": str(exc)},
        ) from exc

    ok = await manager.reset_conversation(conv_uuid)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."},
        )
    return {"status": "success", "conversation_id": str(conv_uuid), "action": "reset"}


@router.post(
    "/preferences",
    status_code=status.HTTP_201_CREATED,
    summary="Save explicitly confirmed non-secret long-term business memory (Dev only)",
)
def save_workspace_preference(
    payload: LongTermMemoryCreateRequest,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> dict:
    try:
        rec = manager.save_long_term_memory(
            memory_type=payload.memory_type,
            memory_key=payload.memory_key,
            memory_value=payload.memory_value,
            confirmed=payload.confirmed,
        )
    except MemorySecurityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "MEMORY_POLICY_VIOLATION", "message": str(exc)},
        ) from exc
    return {"status": "success", "memory": rec}


@router.delete(
    "/{conversation_id}",
    response_model=ConversationDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete conversation, messages, summaries, agent memory, and checkpoints (Dev only)",
)
async def delete_conversation(
    conversation_id: str,
    manager: ConversationMemoryManager = Depends(get_memory_manager),
) -> ConversationDeleteResponse:
    try:
        conv_uuid = validate_conversation_id(conversation_id)
    except MemorySecurityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_CONVERSATION_ID", "message": str(exc)},
        ) from exc

    deleted = await manager.delete_conversation(conv_uuid)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."},
        )
    return ConversationDeleteResponse(conversation_id=str(conv_uuid), deleted=True)
