from functools import lru_cache

from app.ai.tools.base import (
    ActionSchemaSpec,
    ApprovalPolicySummary,
    ToolActionDefinition,
    ToolCategory,
    ToolDefinition,
)
from app.ai.tools.definitions import BUILTIN_TOOL_DEFINITIONS
from app.ai.tools.policies import evaluate_approval_policy


class ToolRegistryError(ValueError):
    """Raised on invalid or duplicate tool registry operations."""


class ToolNotFoundError(ToolRegistryError):
    """Raised when a requested tool identifier is not registered."""


class ToolActionNotFoundError(ToolRegistryError):
    """Raised when a requested action identifier is not registered on a tool."""


class ToolRegistry:
    """Central authoritative registry of FlowPilot AI business automation tools."""

    def __init__(self, *, load_builtin: bool = True, freeze_builtin: bool = True) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self._frozen: bool = False

        if load_builtin:
            for tool in BUILTIN_TOOL_DEFINITIONS:
                self.register_tool(tool)
            if freeze_builtin:
                self.freeze()

    def freeze(self) -> None:
        """Lock the registry to prevent untrusted runtime tool registration."""
        self._frozen = True

    @property
    def is_frozen(self) -> bool:
        return self._frozen

    def register_tool(self, tool: ToolDefinition) -> ToolDefinition:
        """Register a tool deterministically, rejecting duplicate tools or action IDs."""
        if self._frozen:
            raise ToolRegistryError(
                "ToolRegistry is locked; runtime registration of untrusted tools is forbidden."
            )

        tool_id = tool.tool_id.strip()
        if tool_id in self._tools:
            raise ToolRegistryError(f"Duplicate tool registration rejected for '{tool_id}'.")

        seen_actions: set[str] = set()
        for action in tool.supported_actions:
            action_id = action.action_id.strip()
            if action_id in seen_actions:
                raise ToolRegistryError(
                    f"Duplicate action identifier '{action_id}' in tool '{tool_id}'."
                )
            seen_actions.add(action_id)

        self._tools[tool_id] = tool
        return tool

    def get_tool(self, tool_id: str) -> ToolDefinition:
        """Fetch a registered tool definition or raise ToolNotFoundError."""
        cleaned = tool_id.strip()
        tool = self._tools.get(cleaned)
        if tool is None:
            raise ToolNotFoundError(f"Tool '{cleaned}' is not registered.")
        return tool

    def list_tools(
        self,
        *,
        category: ToolCategory | None = None,
        include_disabled: bool = True,
    ) -> list[ToolDefinition]:
        """List registered tools deterministically in sorted order."""
        items = list(self._tools.values())
        if category is not None:
            items = [item for item in items if item.category == category]
        if not include_disabled:
            items = [item for item in items if item.implementation_status.value != "disabled"]
        return sorted(items, key=lambda item: item.tool_id)

    def get_action(self, tool_id: str, action_id: str) -> ToolActionDefinition:
        """Look up a registered action for a tool."""
        tool = self.get_tool(tool_id)
        cleaned_action = action_id.strip()
        action = tool.get_action(cleaned_action)
        if action is None:
            raise ToolActionNotFoundError(
                f"Action '{cleaned_action}' is not registered for tool '{tool.tool_id}'."
            )
        return action

    def list_actions(
        self,
        tool_id: str,
        *,
        include_aliases: bool = True,
    ) -> list[ToolActionDefinition]:
        """List supported actions for a tool."""
        tool = self.get_tool(tool_id)
        actions = list(tool.supported_actions)
        if not include_aliases:
            actions = [act for act in actions if not act.backward_compatible_alias]
        return actions

    def search_tools(self, query: str) -> list[ToolDefinition]:
        """Search registered tools by ID, name, description, integration, or action text."""
        q = query.strip().lower()
        if not q:
            return self.list_tools()

        matches: list[ToolDefinition] = []
        for tool in self.list_tools():
            haystack = " ".join(
                [
                    tool.tool_id,
                    tool.tool_name,
                    tool.description,
                    tool.category.value,
                    tool.required_integration or "",
                    " ".join(act.action_id + " " + act.description for act in tool.supported_actions),
                ]
            ).lower()
            if q in haystack:
                matches.append(tool)
        return matches

    def get_tools_by_category(self, category: ToolCategory) -> list[ToolDefinition]:
        """Return all registered tools in a specific category."""
        return self.list_tools(category=category)

    def validate_tool_action(self, tool_id: str, action_id: str) -> tuple[ToolDefinition, ToolActionDefinition]:
        """Verify that both tool_id and action_id exist in the registry."""
        tool = self.get_tool(tool_id)
        action = self.get_action(tool.tool_id, action_id)
        return tool, action

    def get_tool_schema(self, tool_id: str, action_id: str) -> dict[str, ActionSchemaSpec]:
        """Return input and output schemas for a registered tool action."""
        _, action = self.validate_tool_action(tool_id, action_id)
        return {
            "input_schema": action.input_schema,
            "output_schema": action.output_schema,
        }

    def get_required_permissions(self, tool_id: str, action_id: str) -> list[str]:
        """Return required permissions for a registered tool action."""
        _, action = self.validate_tool_action(tool_id, action_id)
        return list(action.required_permissions)

    def get_approval_policy(self, tool_id: str, action_id: str) -> ApprovalPolicySummary:
        """Compute deterministic risk and approval policy for a tool action."""
        tool, action = self.validate_tool_action(tool_id, action_id)
        return evaluate_approval_policy(tool, action)

    def render_tool_prompt_catalog(
        self,
        *,
        include_aliases: bool = False,
        include_parameters: bool = False,
    ) -> str:
        """Render concise, authoritative tool and action descriptions for LLM prompts."""
        lines: list[str] = []
        for tool in self.list_tools():
            actions = self.list_actions(tool.tool_id, include_aliases=include_aliases)
            if include_parameters:
                action_strs = []
                for act in actions:
                    params = list(act.required_parameters) + [
                        f"{p}?" for p in act.optional_parameters
                    ]
                    action_strs.append(f"{act.action_id}({', '.join(params)})")
                action_block = ", ".join(action_strs)
            else:
                action_block = ", ".join(act.action_id for act in actions)
            integ_note = (
                f"integration={tool.required_integration}"
                if tool.required_integration
                else "internal_capability"
            )
            lines.append(
                f"- {tool.tool_id} ({tool.category.value}, status={tool.implementation_status.value}, "
                f"{integ_note}): actions=[{action_block}]"
            )
        return "\n".join(lines)


@lru_cache(maxsize=1)
def get_tool_registry() -> ToolRegistry:
    """Return the singleton frozen authoritative ToolRegistry."""
    return ToolRegistry(load_builtin=True, freeze_builtin=True)
