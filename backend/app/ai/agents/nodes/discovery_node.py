import time
from typing import Any

from app.ai.agents.nodes._common import make_trace
from app.ai.agents.state import AgentState
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.discovery import ToolDiscovery
from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.schemas.agent import AgentProcessingStage, AgentStatus
from app.schemas.intent import BusinessIntent


def build_discovery_node(
    registry: ToolRegistry | None = None,
    tool_discovery: ToolDiscovery | None = None,
    declaration_builder: FunctionDeclarationBuilder | None = None,
):
    reg = registry or get_tool_registry()
    disc = tool_discovery or ToolDiscovery(registry=reg)
    builder = declaration_builder or FunctionDeclarationBuilder(registry=reg)

    async def discovery_node(state: AgentState) -> dict[str, Any]:
        """Discover candidate tools, schemas, and approval policies from ToolRegistry."""
        t0 = time.perf_counter()
        instruction = state["instruction"]

        candidates = disc.discover(
            primary_intent=BusinessIntent(state["primary_intent"]),
            secondary_intents=[BusinessIntent(s) for s in state.get("secondary_intents", [])],
            requested_actions=state.get("requested_actions", []),
            required_integrations=state.get("required_integrations", []),
            instruction_text=instruction,
        )

        has_sheet_ref = any(kw in instruction.lower() for kw in ("sheet", "spreadsheet", "demo-sheet"))
        has_drive_ref = any(kw in instruction.lower() for kw in ("drive", "folder", "upload"))
        has_report_ref = any(kw in instruction.lower() for kw in ("report", "summary", "summarize"))

        pairs: list[tuple[str, str]] = []
        enriched_candidates: list[dict[str, Any]] = []

        for cand in candidates:
            if cand.tool_id == "google_drive" and has_sheet_ref and not has_drive_ref:
                continue
            tool_def = reg.get_tool(cand.tool_id)
            action_policies = [
                reg.get_approval_policy(cand.tool_id, act_id).model_dump()
                for act_id in cand.actions
            ]
            enriched_candidates.append(
                {
                    "tool_id": cand.tool_id,
                    "tool_name": cand.tool_name,
                    "category": cand.category.value,
                    "actions": cand.actions,
                    "implementation_status": tool_def.implementation_status.value,
                    "connected": tool_def.connected_by_default,
                    "policies": action_policies,
                }
            )
            for act_id in cand.actions:
                pairs.append((cand.tool_id, act_id))

        tool_ids = {t for t, _ in pairs}
        if ("data_validation" in tool_ids or has_report_ref) and "report_generator" not in tool_ids:
            pairs.append(("report_generator", "generate_summary"))
        if "google_sheets" in tool_ids and "data_validation" not in tool_ids and "order" in instruction.lower():
            pairs.append(("data_validation", "validate_records"))
            pairs.append(("data_validation", "detect_duplicates"))

        declarations = builder.build_for_pairs(pairs)
        fn_names = [d.name for d in declarations]

        return {
            "candidate_tools": enriched_candidates,
            "candidate_function_names": fn_names,
            "current_stage": AgentProcessingStage.REASONING.value,
            "agent_status": AgentStatus.SELECTING_TOOLS.value,
            **make_trace(
                node="tool_discovery",
                started_at=t0,
                stage=AgentProcessingStage.TOOL_DISCOVERY.value,
                status=AgentStatus.SELECTING_TOOLS.value,
                transition=f"tool_discovery->reasoning(candidates={len(fn_names)})",
            ),
        }

    return discovery_node
