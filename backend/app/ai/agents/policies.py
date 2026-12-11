import json
from typing import Any

from app.ai.agents.state import AgentState

_SENSITIVE_ARG_KEYS: frozenset[str] = frozenset(
    {"api_key", "token", "password", "secret", "body", "rows", "values"}
)


def canonical_tool_signature(function_name: str, arguments: dict[str, Any]) -> str:
    """Create a deterministic normalized signature to detect repeated identical tool calls."""
    serialized = json.dumps(arguments or {}, sort_keys=True, default=str)
    return f"{function_name.strip()}::{serialized}"


def redact_arguments_for_summary(arguments: dict[str, Any]) -> dict[str, Any]:
    """Produce a safe, truncated argument summary without leaking raw bodies or secrets."""
    summary: dict[str, Any] = {}
    for key, val in (arguments or {}).items():
        if key.lower() in _SENSITIVE_ARG_KEYS:
            if isinstance(val, str):
                summary[key] = f"<redacted_text len={len(val)}>"
            elif isinstance(val, list):
                summary[key] = f"<redacted_list items={len(val)}>"
            else:
                summary[key] = "<redacted>"
        elif isinstance(val, str) and len(val) > 80:
            summary[key] = f"{val[:77]}..."
        else:
            summary[key] = val
    return summary


class AgentPolicyGuard:
    """Deterministic safety policy evaluator for the LangGraph execution loop."""

    @staticmethod
    def is_iteration_limit_reached(state: AgentState) -> bool:
        return state["iteration_count"] >= state["max_iterations"]

    @staticmethod
    def is_llm_limit_reached(state: AgentState) -> bool:
        return state["model_invocation_count"] >= state["max_llm_calls"]

    @staticmethod
    def is_tool_call_limit_reached(state: AgentState) -> bool:
        return state["tool_call_count"] >= state["max_tool_calls"]

    @staticmethod
    def is_repeated_tool_call(state: AgentState, signature: str) -> bool:
        return signature in state.get("seen_tool_signatures", [])
