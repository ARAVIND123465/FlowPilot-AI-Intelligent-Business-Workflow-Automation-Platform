from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.ai.base import LLMError
from app.ai.intent import IntentClassifier
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.ai.tools.base import ToolCategory, ToolImplementationStatus
from app.ai.tools.discovery import ToolDiscovery
from app.ai.tools.registry import (
    ToolNotFoundError,
    ToolRegistry,
    get_tool_registry,
)
from app.ai.tools.validator import ToolValidator
from app.api.routes.ai import get_prompt_builder
from app.api.routes.llm import ensure_local_development_only
from app.schemas.tools import (
    ToolActionsResponse,
    ToolDetailResponse,
    ToolDiscoveryRequest,
    ToolDiscoveryResponse,
    ToolListResponse,
    ToolValidationRequest,
    ToolValidationResponse,
)

router = APIRouter(prefix="/tools", tags=["Tool Registry"])


def get_tool_discovery(
    registry: ToolRegistry = Depends(get_tool_registry),
) -> ToolDiscovery:
    """Provide ToolDiscovery backed by the authoritative singleton ToolRegistry."""
    return ToolDiscovery(registry=registry)


def get_tool_validator(
    registry: ToolRegistry = Depends(get_tool_registry),
) -> ToolValidator:
    """Provide ToolValidator backed by the authoritative singleton ToolRegistry."""
    return ToolValidator(registry=registry)


@router.get(
    "",
    response_model=ToolListResponse,
    status_code=status.HTTP_200_OK,
    summary="List registered FlowPilot AI tools",
)
def list_registered_tools(
    category: ToolCategory | None = Query(default=None),
    implementation_status: ToolImplementationStatus | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, min_length=1, max_length=100),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> ToolListResponse:
    """Return authoritative tool definitions from ToolRegistry without executing any action."""
    tools = registry.search_tools(q) if q else registry.list_tools(category=category)
    if q and category is not None:
        tools = [item for item in tools if item.category == category]
    if implementation_status is not None:
        tools = [item for item in tools if item.implementation_status == implementation_status]

    return ToolListResponse(
        total=len(tools),
        execution_available=False,
        tools=tools,
    )


@router.get(
    "/{tool_id}",
    response_model=ToolDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a registered tool definition by ID",
)
def get_registered_tool(
    tool_id: str,
    registry: ToolRegistry = Depends(get_tool_registry),
) -> ToolDetailResponse:
    """Return full metadata and supported actions for a registered tool."""
    try:
        tool = registry.get_tool(tool_id)
    except ToolNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TOOL_NOT_FOUND", "message": str(exc)},
        ) from exc

    return ToolDetailResponse(execution_available=False, tool=tool)


@router.get(
    "/{tool_id}/actions",
    response_model=ToolActionsResponse,
    status_code=status.HTTP_200_OK,
    summary="List action definitions and schemas for a registered tool",
)
def list_tool_actions(
    tool_id: str,
    include_aliases: bool = Query(default=True),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> ToolActionsResponse:
    """Return input/output schemas, permissions, and risk metadata for a tool's actions."""
    try:
        tool = registry.get_tool(tool_id)
    except ToolNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TOOL_NOT_FOUND", "message": str(exc)},
        ) from exc

    actions = registry.list_actions(tool.tool_id, include_aliases=include_aliases)
    return ToolActionsResponse(
        tool_id=tool.tool_id,
        implementation_status=tool.implementation_status,
        execution_available=False,
        actions=actions,
    )


@router.post(
    "/discover",
    response_model=ToolDiscoveryResponse,
    status_code=status.HTTP_200_OK,
    summary="Discover candidate tools for a business instruction or intent (Dev only)",
    dependencies=[Depends(ensure_local_development_only)],
)
async def discover_candidate_tools(
    payload: ToolDiscoveryRequest,
    registry: ToolRegistry = Depends(get_tool_registry),
    discovery: ToolDiscovery = Depends(get_tool_discovery),
    llm_service: LLMService = Depends(get_llm_service),
    prompt_builder: PromptBuilder = Depends(get_prompt_builder),
) -> ToolDiscoveryResponse:
    """Discover candidate registered tools using intent classification and/or metadata criteria."""
    if (
        not payload.instruction
        and payload.primary_intent is None
        and not payload.secondary_intents
        and not payload.requested_actions
        and not payload.required_integrations
        and not payload.categories
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "EMPTY_DISCOVERY_QUERY",
                "message": "Provide either 'instruction' or intent/action/integration discovery criteria.",
            },
        )

    classified_intent = payload.primary_intent
    secondary_intents = list(payload.secondary_intents)
    requested_actions = list(payload.requested_actions)
    required_integrations = list(payload.required_integrations)

    if (
        payload.instruction
        and payload.primary_intent is None
        and llm_service.config.api_key
    ):
        classifier = IntentClassifier(
            llm_service=llm_service,
            prompt_builder=prompt_builder,
            tool_discovery=discovery,
        )
        try:
            classified = await classifier.classify(instruction=payload.instruction)
            classified_intent = classified.primary_intent
            secondary_intents = list(classified.secondary_intents)
            requested_actions.extend(a.action for a in classified.requested_actions)
            required_integrations.extend(i.value for i in classified.required_integrations)
        except LLMError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail={"code": exc.code, "message": exc.message},
            ) from exc

    candidates = discovery.discover(
        primary_intent=classified_intent,
        secondary_intents=secondary_intents,
        requested_actions=requested_actions,
        required_integrations=required_integrations,
        categories=payload.categories,
        instruction_text=payload.instruction,
    )

    return ToolDiscoveryResponse(
        status="success",
        classified_intent=classified_intent,
        candidate_tools=candidates,
        execution_available=False,
    )


@router.post(
    "/validate",
    response_model=ToolValidationResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate a proposed tool action and parameters without executing (Dev only)",
    dependencies=[Depends(ensure_local_development_only)],
)
def validate_proposed_tool_action(
    payload: ToolValidationRequest,
    validator: ToolValidator = Depends(get_tool_validator),
) -> ToolValidationResponse:
    """Deterministically validate tool, action, parameters, permissions, and approval policy."""
    return validator.validate(
        tool_id=payload.tool_id,
        action_id=payload.action_id,
        parameters=payload.parameters,
        mode=payload.mode,
    )
