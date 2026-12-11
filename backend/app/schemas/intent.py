from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.llm import LLMUsageSchema
from app.schemas.workflow import PlannedIntegration

DEFAULT_INTENT_PROMPT_VERSION = "intent_classification_v1"
MAX_INTENT_INSTRUCTION_LENGTH = 4000


class BusinessIntent(str, Enum):
    """Controlled FlowPilot AI business intent taxonomy."""

    DATA_RETRIEVAL = "data_retrieval"
    DATA_VALIDATION = "data_validation"
    DUPLICATE_DETECTION = "duplicate_detection"
    ORDER_PROCESSING = "order_processing"
    EMAIL_AUTOMATION = "email_automation"
    NOTIFICATION = "notification"
    DOCUMENT_MANAGEMENT = "document_management"
    FILE_PROCESSING = "file_processing"
    REPORT_GENERATION = "report_generation"
    APPROVAL_REQUEST = "approval_request"
    MULTI_STEP_WORKFLOW = "multi_step_workflow"
    GENERAL_BUSINESS_QUESTION = "general_business_question"
    CLARIFICATION_REQUIRED = "clarification_required"
    UNSUPPORTED = "unsupported"


class EntityType(str, Enum):
    """Controlled entity categories extracted from business instructions."""

    DATA_SOURCE = "data_source"
    SPREADSHEET_NAME = "spreadsheet_name"
    SPREADSHEET_ID = "spreadsheet_id"
    FILE_NAME = "file_name"
    FILE_TYPE = "file_type"
    CUSTOMER_NAME = "customer_name"
    ORDER_ID = "order_id"
    EMAIL_ADDRESS = "email_address"
    SLACK_CHANNEL = "slack_channel"
    DRIVE_FOLDER = "drive_folder"
    DATE_OR_RANGE = "date_or_range"
    BUSINESS_CONDITION = "business_condition"
    APPROVAL_REQUIREMENT = "approval_requirement"


class RoutingDestination(str, Enum):
    """Deterministic downstream processing stages (metadata only)."""

    WORKFLOW_PLANNING = "workflow_planning"
    CLARIFICATION = "clarification"
    BUSINESS_ASSISTANCE = "business_assistance"
    UNSUPPORTED_REQUEST = "unsupported_request"


class ExtractedEntity(BaseModel):
    """Business entity grounded in the user's instruction (unverified by default)."""

    model_config = ConfigDict(extra="forbid")

    type: EntityType
    value: str = Field(min_length=1, max_length=200)
    explicitly_provided: bool = True
    verified: bool = Field(
        default=False,
        description="Extracted entities are never assumed authorized or verified.",
    )


class RequestedAction(BaseModel):
    """Normalized action requested by the user instruction."""

    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=120)
    target: str | None = Field(default=None, max_length=120)
    requires_approval: bool = False


class MissingInformation(BaseModel):
    """Explicit missing detail and concise clarification question."""

    model_config = ConfigDict(extra="forbid")

    field_name: str = Field(min_length=1, max_length=80)
    question: str = Field(min_length=1, max_length=300)
    reason: str | None = Field(default=None, max_length=300)


class IntentRoutingResult(BaseModel):
    """Deterministic routing decision metadata returned by IntentRouter."""

    model_config = ConfigDict(extra="forbid")

    next_stage: RoutingDestination
    routing_reason: str = Field(min_length=1, max_length=300)
    can_proceed_to_planning: bool
    requires_clarification: bool
    requires_approval: bool


class IntentClassificationPayload(BaseModel):
    """Schema passed to the LLM for structured intent classification output."""

    model_config = ConfigDict(extra="forbid")

    primary_intent: BusinessIntent
    secondary_intents: list[BusinessIntent] = Field(default_factory=list)
    business_objective: str = Field(min_length=3, max_length=400)
    requested_actions: list[RequestedAction] = Field(default_factory=list)
    required_integrations: list[PlannedIntegration] = Field(default_factory=list)
    data_sources: list[str] = Field(default_factory=list)
    entities: list[ExtractedEntity] = Field(default_factory=list)
    missing_information: list[MissingInformation] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    is_ambiguous: bool = False
    requires_clarification: bool = False
    requires_approval: bool = False
    is_supported: bool = True
    unsupported_reason: str | None = Field(default=None, max_length=300)
    model_confidence_estimate: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Un-calibrated model-reported estimate, not a statistical probability.",
    )


class IntentClassificationRequest(BaseModel):
    """Incoming request body for POST /api/v1/ai/intent."""

    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(
        ...,
        min_length=1,
        max_length=MAX_INTENT_INSTRUCTION_LENGTH,
        description="Natural-language business instruction to classify and route.",
        examples=[
            "Read customer orders from Google Sheets, remove duplicates from the results and send confirmation emails."
        ],
    )
    prompt_version: str = Field(
        default=DEFAULT_INTENT_PROMPT_VERSION,
        min_length=1,
        max_length=64,
        description="Versioned intent classification prompt template identifier.",
    )
    max_regeneration_attempts: int = Field(
        default=1,
        ge=0,
        le=1,
        description="Maximum regeneration retries on invalid structured output (0 or 1).",
    )

    @field_validator("instruction")
    @classmethod
    def validate_non_empty_instruction(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction must not be empty or whitespace only.")
        return cleaned

    @field_validator("prompt_version")
    @classmethod
    def normalize_prompt_version(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned or DEFAULT_INTENT_PROMPT_VERSION


class CandidateToolMetadata(BaseModel):
    """Registered candidate tool metadata identified from an intent classification."""

    model_config = ConfigDict(extra="forbid")

    tool_id: str
    tool_name: str
    category: str
    actions: list[str]
    implementation_status: str


class IntentClassificationResult(BaseModel):
    """Validated response payload returned by POST /api/v1/ai/intent."""

    status: str = "success"
    primary_intent: BusinessIntent
    secondary_intents: list[BusinessIntent]
    business_objective: str
    requested_actions: list[RequestedAction]
    required_integrations: list[PlannedIntegration]
    data_sources: list[str]
    entities: list[ExtractedEntity]
    missing_information: list[MissingInformation]
    clarification_questions: list[str]
    is_ambiguous: bool
    requires_clarification: bool
    requires_approval: bool
    is_supported: bool
    unsupported_reason: str | None = None
    next_stage: RoutingDestination
    routing: IntentRoutingResult
    candidate_tools: list[CandidateToolMetadata] = Field(default_factory=list)
    model_confidence_estimate: float | None = None
    prompt_version: str
    provider: str
    model: str
    attempts: int = Field(ge=1, le=2)
    usage: LLMUsageSchema | None = None
