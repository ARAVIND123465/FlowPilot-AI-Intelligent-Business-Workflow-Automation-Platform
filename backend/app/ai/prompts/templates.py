from dataclasses import dataclass

from app.ai.prompts.intent_prompts import (
    INTENT_FEW_SHOT_EXAMPLES,
    build_intent_classification_instructions,
)
from app.ai.tools.registry import get_tool_registry


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    """Provider-independent, versioned business prompt template."""

    version: str
    task_name: str
    description: str
    instructions: str
    response_format: str
    supports_few_shot: bool = True
    custom_examples: str | None = None


PROMPT_TEMPLATES: dict[str, PromptTemplate] = {
    "business_assistant_v1": PromptTemplate(
        version="business_assistant_v1",
        task_name="Business Instruction Understanding",
        description=(
            "General FlowPilot AI business workflow assistant covering objective identification, "
            "suggested steps, planned integrations, missing info, approvals, and safety."
        ),
        instructions=(
            "Analyze the business instruction below. Identify the core business objective, "
            "propose clear workflow steps, list required planned integrations, call out missing "
            "information, note whether human approval is required, and remind the user clearly "
            "if an action is only a plan and has not been executed."
        ),
        response_format=(
            "Respond in concise, well-structured plain English using clear labels: "
            "Objective, Suggested Workflow Steps, Required Integrations, Human Approval, "
            "Missing Information (if any), and Status Note."
        ),
        supports_few_shot=True,
    ),
    "workflow_planning_v1": PromptTemplate(
        version="workflow_planning_v1",
        task_name="Workflow Planning Suggestions",
        description="Zero-shot or few-shot step-by-step business workflow planner.",
        instructions=(
            "Understand the business objective, decompose the instruction into smaller logical tasks, "
            "select registered tools from ToolRegistry, identify required parameters, dependencies, "
            "possible parallel operations, business conditions, approval checkpoints, and missing information. "
            "Registered ToolRegistry capabilities:\n"
            f"{get_tool_registry().render_tool_prompt_catalog(include_aliases=False)}\n"
            "Never include unsupported operations and never claim any workflow has been executed."
        ),
        response_format=(
            "Provide a numbered workflow outline with concise plain-English explanations for each stage "
            "and a clear list of prerequisites."
        ),
        supports_few_shot=True,
    ),
    "clarification_v1": PromptTemplate(
        version="clarification_v1",
        task_name="Missing Information Identification",
        description="Detects ambiguities and missing operational parameters in a business request.",
        instructions=(
            "Review the business instruction specifically to detect missing inputs, ambiguous rules, "
            "unspecified data sources, or missing destination details needed before a workflow can be designed."
        ),
        response_format=(
            "List: (1) Understood Goal, (2) Missing Information Questions (bulleted), "
            "and (3) Assumed Planned Integrations."
        ),
        supports_few_shot=True,
    ),
    "summarization_v1": PromptTemplate(
        version="summarization_v1",
        task_name="Business Task Summarization",
        description="Summarizes verbose or multi-part business automation requests concisely.",
        instructions=(
            "Summarize the business instruction into a crisp executive brief highlighting the primary goal, "
            "data inputs, expected outputs, and stakeholders."
        ),
        response_format=(
            "Provide a 3-to-5 bullet summary in plain business English without technical jargon."
        ),
        supports_few_shot=False,
    ),
    "unsupported_v1": PromptTemplate(
        version="unsupported_v1",
        task_name="Unsupported Request Handling",
        description="Evaluates requests for unsupported, destructive, or out-of-scope operations.",
        instructions=(
            "Evaluate whether the user's request involves unsupported actions (such as direct SQL deletion, "
            "arbitrary code execution, or accessing credentials). If unsupported, politely explain why "
            "and suggest a safe workflow-oriented alternative."
        ),
        response_format=(
            "State clearly whether the request is Supported or Unsupported, explain the safety boundary, "
            "and recommend a safe alternative."
        ),
        supports_few_shot=True,
    ),
    "approval_review_v1": PromptTemplate(
        version="approval_review_v1",
        task_name="Human Approval Identification",
        description="Identifies external or high-impact steps requiring human sign-off.",
        instructions=(
            "Inspect the requested business workflow and highlight every action that affects external "
            "customers, financial data, or shared systems and therefore requires a human approval gate."
        ),
        response_format=(
            "List: (1) Actions Requiring Human Approval, (2) Risk Reason, and (3) Recommended Approval Gate."
        ),
        supports_few_shot=True,
    ),
    "structured_workflow_v1": PromptTemplate(
        version="structured_workflow_v1",
        task_name="Structured Workflow JSON Planning",
        description=(
            "Converts a natural-language business instruction into a strict, schema-validated "
            "FlowPilot AI workflow plan JSON object."
        ),
        instructions=(
            "Analyze the untrusted user business instruction and produce a structured workflow planning JSON object. "
            "Follow these rules strictly:\n"
            "1. Understand the business objective and assign a concise workflow_name, workflow_description, and snake_case intent.\n"
            "2. Produce an ordered list of workflow steps using ONLY these registered tools and actions from ToolRegistry:\n"
            f"{get_tool_registry().render_tool_prompt_catalog(include_aliases=True)}\n"
            "3. Assign sequential positive integer step_id values (1, 2, 3...) and valid depends_on step_id references without cycles.\n"
            "4. NEVER invent spreadsheet IDs, email addresses, file IDs, channel names, or credentials. Keep missing parameters out of parameters and list them explicitly in missing_information.\n"
            "5. If the request is destructive (e.g. deleting database records), requests secrets/API keys, or uses unsupported tools/code execution, set planning_status to 'unsupported' and steps to [].\n"
            "6. Set planning_status to 'clarification_required' when required parameters or sources are missing; otherwise set 'planned'.\n"
            "7. Flag approval_requirement.required = true for sending emails, posting external notifications, or modifying external records.\n"
            "8. Never claim any workflow or integration has been executed; all tools are planned capabilities."
        ),
        response_format=(
            "Return ONLY valid JSON conforming strictly to the provided WorkflowPlan JSON schema "
            "(schema_version='1.0'). Do not include extra keys or markdown commentary."
        ),
        supports_few_shot=False,
    ),
    "intent_classification_v1": PromptTemplate(
        version="intent_classification_v1",
        task_name="Business Intent Classification & Entity Extraction",
        description=(
            "Classifies natural-language business instructions against the controlled FlowPilot AI "
            "intent taxonomy, extracts grounded entities, detects missing info, and determines routing."
        ),
        instructions=build_intent_classification_instructions(),
        response_format=(
            "Return ONLY valid JSON conforming strictly to the IntentClassificationPayload schema. "
            "Do not include extra keys or claim any workflow has been executed."
        ),
        supports_few_shot=True,
        custom_examples=INTENT_FEW_SHOT_EXAMPLES,
    ),
    "workflow_decomposition_v1": PromptTemplate(
        version="workflow_decomposition_v1",
        task_name="Intelligent Workflow Task Decomposition",
        description=(
            "Decomposes natural-language business instructions into atomic registered workflow tasks "
            "with dependencies, conditions, triggers, and missing information."
        ),
        instructions=(
            "Decompose the untrusted user business instruction into fine-grained atomic tasks conforming to "
            "TaskDecompositionPayload. Follow these rules strictly:\n"
            "1. Use sequential step_id values formatted as 'step_1', 'step_2', 'step_3', ...\n"
            "2. Select ONLY registered tools, actions, and exact parameter names from ToolRegistry below:\n"
            f"{get_tool_registry().render_tool_prompt_catalog(include_aliases=False, include_parameters=True)}\n"
            "3. Decompose multi-part requests cleanly (for example: read rows -> validate_records -> "
            "detect_duplicates -> filter_duplicates -> draft_email / send_email -> generate_summary).\n"
            "4. Specify explicit_depends_on step IDs without cycles or self-dependencies.\n"
            "5. If the instruction expresses a business condition (e.g., if duplicates exist or if validation fails), "
            "represent it with a restricted WorkflowCondition using only allowed operators "
            "(equals, not_equals, greater_than, less_than, contains, exists, is_empty).\n"
            "6. NEVER invent spreadsheet IDs, email addresses, Slack channels, file references, folder IDs, or credentials. "
            "Omit missing values from parameters and record them explicitly in missing_information.\n"
            "7. If the instruction asks for destructive database deletion, raw SQL, arbitrary code execution, or secrets, "
            "set planning_status='unsupported' and tasks=[].\n"
            "8. Never claim any workflow has been executed."
        ),
        response_format=(
            "Return ONLY valid JSON conforming strictly to the TaskDecompositionPayload schema."
        ),
        supports_few_shot=False,
    ),
}
