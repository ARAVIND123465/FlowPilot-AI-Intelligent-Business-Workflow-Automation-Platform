from app.ai.tools.base import ToolCategory, ToolDefinition
from app.ai.tools.policies import evaluate_approval_policy
from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.schemas.intent import BusinessIntent
from app.schemas.tools import CandidateToolResult

_INTENT_TO_TOOLS: dict[BusinessIntent, tuple[tuple[str, tuple[str, ...]], ...]] = {
    BusinessIntent.DATA_RETRIEVAL: (
        ("google_sheets", ("read_rows", "get_columns")),
        ("google_drive", ("list_files", "read_file")),
    ),
    BusinessIntent.DATA_VALIDATION: (
        ("data_validation", ("validate_records", "identify_missing_values", "validate_email_format")),
        ("csv_processor", ("validate_columns",)),
        ("excel_processor", ("validate_columns",)),
    ),
    BusinessIntent.DUPLICATE_DETECTION: (
        ("data_validation", ("detect_duplicates", "filter_duplicates")),
    ),
    BusinessIntent.ORDER_PROCESSING: (
        ("google_sheets", ("read_rows", "append_rows", "update_rows")),
        ("data_validation", ("validate_records", "detect_duplicates")),
        ("csv_processor", ("read_csv", "extract_rows")),
    ),
    BusinessIntent.EMAIL_AUTOMATION: (
        ("gmail", ("draft_email", "send_email")),
    ),
    BusinessIntent.NOTIFICATION: (
        ("slack", ("send_message", "notify_channel")),
    ),
    BusinessIntent.DOCUMENT_MANAGEMENT: (
        ("google_drive", ("list_files", "read_file", "upload_file")),
    ),
    BusinessIntent.FILE_PROCESSING: (
        ("csv_processor", ("read_csv", "validate_columns", "extract_rows")),
        ("excel_processor", ("read_excel", "list_sheets", "validate_columns", "extract_rows")),
    ),
    BusinessIntent.REPORT_GENERATION: (
        ("report_generator", ("generate_summary", "generate_validation_report", "generate_duplicate_report")),
    ),
    BusinessIntent.APPROVAL_REQUEST: (
        ("gmail", ("send_email",)),
        ("slack", ("notify_channel",)),
    ),
}

_INTEGRATION_TO_TOOL: dict[str, str] = {
    "google_sheets": "google_sheets",
    "gmail": "gmail",
    "slack": "slack",
    "google_drive": "google_drive",
}


class ToolDiscovery:
    """Identifies candidate registered tools from intent, actions, integrations, and categories."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self._registry = registry or get_tool_registry()

    def discover(
        self,
        *,
        primary_intent: BusinessIntent | None = None,
        secondary_intents: list[BusinessIntent] | None = None,
        requested_actions: list[str] | None = None,
        required_integrations: list[str] | None = None,
        categories: list[ToolCategory] | None = None,
        instruction_text: str | None = None,
    ) -> list[CandidateToolResult]:
        """Discover candidate tools and metadata without executing or invoking any tool."""
        if primary_intent == BusinessIntent.UNSUPPORTED:
            return []

        candidates: dict[str, dict] = {}

        def add_candidate(tool: ToolDefinition, action_ids: list[str], reason: str) -> None:
            entry = candidates.setdefault(
                tool.tool_id,
                {"tool": tool, "actions": [], "reasons": []},
            )
            for aid in action_ids:
                if aid not in entry["actions"] and tool.get_action(aid) is not None:
                    entry["actions"].append(aid)
            if reason not in entry["reasons"]:
                entry["reasons"].append(reason)

        # 1. Intent-based mapping
        intents: list[BusinessIntent] = []
        if primary_intent is not None:
            intents.append(primary_intent)
        for sec in secondary_intents or []:
            if sec not in intents:
                intents.append(sec)

        for intent in intents:
            for tool_id, default_actions in _INTENT_TO_TOOLS.get(intent, ()):
                tool = self._registry.get_tool(tool_id)
                add_candidate(
                    tool,
                    list(default_actions),
                    f"Matches intent '{intent.value}'.",
                )

        # 2. Required integration mapping
        for integ in required_integrations or []:
            mapped_id = _INTEGRATION_TO_TOOL.get(integ.strip().lower())
            if mapped_id:
                tool = self._registry.get_tool(mapped_id)
                primary_actions = [
                    act.action_id
                    for act in self._registry.list_actions(tool.tool_id, include_aliases=False)
                ]
                add_candidate(
                    tool,
                    primary_actions,
                    f"Requires planned integration '{integ}'.",
                )

        # 3. Category filter expansion (only if explicitly requested)
        for cat in categories or []:
            for tool in self._registry.get_tools_by_category(cat):
                primary_actions = [
                    act.action_id
                    for act in self._registry.list_actions(tool.tool_id, include_aliases=False)
                ]
                add_candidate(
                    tool,
                    primary_actions,
                    f"Matches category '{cat.value}'.",
                )

        # 4. Requested action / description keyword hints
        search_terms = [act.strip().lower() for act in (requested_actions or []) if act.strip()]
        if instruction_text:
            lowered_instr = instruction_text.lower()
            keyword_hints = {
                "spreadsheet": "google_sheets",
                "google sheets": "google_sheets",
                "email": "gmail",
                "gmail": "gmail",
                "slack": "slack",
                "drive": "google_drive",
                "csv": "csv_processor",
                "excel": "excel_processor",
                "xlsx": "excel_processor",
                "duplicate": "data_validation",
                "validate": "data_validation",
                "report": "report_generator",
                "summary": "report_generator",
            }
            for kw, tool_id in keyword_hints.items():
                if kw in lowered_instr:
                    tool = self._registry.get_tool(tool_id)
                    primary_actions = [
                        act.action_id
                        for act in self._registry.list_actions(tool.tool_id, include_aliases=False)
                    ]
                    add_candidate(
                        tool,
                        primary_actions,
                        f"Instruction references '{kw}'.",
                    )

        for term in search_terms:
            exact_matched = False
            for tool in self._registry.list_tools():
                exact_acts = [
                    act.action_id
                    for act in self._registry.list_actions(tool.tool_id, include_aliases=False)
                    if act.action_id == term
                ]
                if exact_acts:
                    exact_matched = True
                    add_candidate(
                        tool,
                        exact_acts,
                        f"Matches requested action '{term}'.",
                    )

            if exact_matched:
                continue

            tokens = [
                tok
                for tok in term.replace("_", " ").split()
                if len(tok) > 4 and tok not in {"records", "values", "files", "orders"}
            ]
            for tool in self._registry.list_tools():
                matched_acts = [
                    act.action_id
                    for act in self._registry.list_actions(tool.tool_id, include_aliases=False)
                    if any(tok in act.action_id.lower() for tok in tokens)
                ]
                if matched_acts:
                    add_candidate(
                        tool,
                        matched_acts,
                        f"Matches requested action '{term}'.",
                    )

        results: list[CandidateToolResult] = []
        for tool_id, data in candidates.items():
            tool: ToolDefinition = data["tool"]
            actions: list[str] = data["actions"]
            if not actions:
                actions = [
                    act.action_id
                    for act in self._registry.list_actions(tool.tool_id, include_aliases=False)
                ]
            any_approval = any(
                evaluate_approval_policy(tool, tool.get_action(aid)).requires_approval
                for aid in actions
                if tool.get_action(aid) is not None
            )
            results.append(
                CandidateToolResult(
                    tool_id=tool_id,
                    tool_name=tool.tool_name,
                    category=tool.category,
                    actions=actions,
                    implementation_status=tool.implementation_status,
                    required_integration=tool.required_integration,
                    requires_approval_for_some_actions=any_approval,
                    match_reason=" ".join(data["reasons"]),
                )
            )

        return results
