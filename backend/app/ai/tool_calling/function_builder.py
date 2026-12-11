from typing import Any

from app.ai.tools.base import ParameterFieldDefinition, ParameterType, ToolActionDefinition, ToolDefinition
from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.schemas.tool_calling import FunctionDeclarationSchema


def _field_to_json_schema(field: ParameterFieldDefinition, action_id: str) -> dict[str, Any]:
    """Convert a ParameterFieldDefinition into Gemini-compatible JSON Schema."""
    prop: dict[str, Any] = {
        "type": field.param_type.value,
        "description": field.description,
    }
    if field.allowed_values:
        prop["enum"] = list(field.allowed_values)
    if field.param_type == ParameterType.ARRAY:
        if field.name in {"rows", "values"}:
            prop["items"] = {"type": "string"} if action_id == "update_rows" and field.name == "missing" else {"type": "object"}
        else:
            prop["items"] = {"type": "string"}
    return prop


class FunctionDeclarationBuilder:
    """Builds Gemini-compatible function declarations from ToolRegistry with collision detection."""

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        *,
        include_aliases: bool = False,
    ) -> None:
        self._registry = registry or get_tool_registry()
        self._include_aliases = include_aliases
        self._name_to_pair: dict[str, tuple[str, str]] = {}
        self._pair_to_name: dict[tuple[str, str], str] = {}
        self._declarations: dict[str, FunctionDeclarationSchema] = {}
        self._build_index()

    @staticmethod
    def make_function_name(tool_id: str, action_id: str) -> str:
        """Deterministic canonical function name for a registered (tool_id, action_id) pair."""
        return f"{tool_id}_{action_id}"

    def _register_declaration(
        self,
        tool: ToolDefinition,
        action: ToolActionDefinition,
    ) -> FunctionDeclarationSchema:
        func_name = self.make_function_name(tool.tool_id, action.action_id)
        pair = (tool.tool_id, action.action_id)

        if func_name in self._name_to_pair and self._name_to_pair[func_name] != pair:
            existing_pair = self._name_to_pair[func_name]
            raise ValueError(
                f"Function naming collision detected for '{func_name}' between {existing_pair} and {pair}."
            )

        properties: dict[str, Any] = {}
        for field in action.input_schema.fields:
            properties[field.name] = _field_to_json_schema(field, action.action_id)

        parameters_schema: dict[str, Any] = {
            "type": "object",
            "properties": properties,
        }
        if action.required_parameters:
            parameters_schema["required"] = list(action.required_parameters)

        policy = self._registry.get_approval_policy(tool.tool_id, action.action_id)
        declaration = FunctionDeclarationSchema(
            name=func_name,
            description=action.description,
            parameters=parameters_schema,
            tool_id=tool.tool_id,
            action_id=action.action_id,
            implementation_status=tool.implementation_status.value,
            requires_approval=policy.requires_approval,
        )

        self._name_to_pair[func_name] = pair
        self._pair_to_name[pair] = func_name
        self._declarations[func_name] = declaration
        return declaration

    def _build_index(self) -> None:
        for tool in self._registry.list_tools():
            for action in self._registry.list_actions(
                tool.tool_id,
                include_aliases=self._include_aliases,
            ):
                self._register_declaration(tool, action)

    def register_custom_action(
        self,
        tool: ToolDefinition,
        action: ToolActionDefinition,
    ) -> FunctionDeclarationSchema:
        """Register an additional action schema while rejecting name collisions."""
        return self._register_declaration(tool, action)

    def resolve(self, function_name: str) -> tuple[str, str] | None:
        """Resolve a Gemini function name back to (tool_id, action_id)."""
        return self._name_to_pair.get(function_name.strip())

    def get_declaration(self, function_name: str) -> FunctionDeclarationSchema | None:
        """Return a built FunctionDeclarationSchema by function name."""
        return self._declarations.get(function_name.strip())

    def build_all(self) -> list[FunctionDeclarationSchema]:
        """Return all registered function declarations in deterministic order."""
        return [self._declarations[name] for name in sorted(self._declarations)]

    def build_for_pairs(
        self,
        pairs: list[tuple[str, str]],
    ) -> list[FunctionDeclarationSchema]:
        """Build declarations for an ordered list of (tool_id, action_id) pairs."""
        selected: list[FunctionDeclarationSchema] = []
        seen: set[str] = set()
        for tool_id, action_id in pairs:
            func_name = self._pair_to_name.get((tool_id, action_id))
            if func_name and func_name not in seen:
                seen.add(func_name)
                selected.append(self._declarations[func_name])
        return selected

    def build_for_tool_actions(
        self,
        tool_actions: dict[str, list[str]],
    ) -> list[FunctionDeclarationSchema]:
        """Build declarations for a mapping of tool_id -> action_ids."""
        pairs: list[tuple[str, str]] = []
        for tool_id, action_ids in tool_actions.items():
            for action_id in action_ids:
                pairs.append((tool_id, action_id))
        return self.build_for_pairs(pairs)
