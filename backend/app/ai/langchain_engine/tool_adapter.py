from typing import Any

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field, create_model

from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.base import ParameterFieldDefinition, ParameterType
from app.ai.tools.registry import ToolRegistry, get_tool_registry

_PYTHON_TYPE_MAP: dict[ParameterType, Any] = {
    ParameterType.STRING: str,
    ParameterType.INTEGER: int,
    ParameterType.NUMBER: float,
    ParameterType.BOOLEAN: bool,
    ParameterType.ARRAY: list[Any],
    ParameterType.OBJECT: dict[str, Any],
}


def _blocked_direct_execution(**_: Any) -> str:
    """Safety guard: LangChain tools carry schemas only; simulation runs via ToolDispatcher."""
    raise RuntimeError(
        "Direct LangChain StructuredTool execution is disabled. Route proposed calls through ToolDispatcher."
    )


def _build_pydantic_args_schema(
    model_name: str,
    fields: list[ParameterFieldDefinition],
    required_names: set[str],
) -> type[BaseModel]:
    field_specs: dict[str, tuple[Any, Any]] = {}
    for f in fields:
        py_type = _PYTHON_TYPE_MAP.get(f.param_type, Any)
        is_req = f.name in required_names or f.required
        if is_req:
            field_specs[f.name] = (
                py_type,
                Field(..., description=f.description),
            )
        else:
            field_specs[f.name] = (
                py_type | None,
                Field(default=f.default, description=f.description),
            )
    return create_model(model_name, **field_specs)  # type: ignore[call-overload]


class ToolAdapter:
    """Converts authoritative ToolRegistry actions into LangChain StructuredTool schemas."""

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        declaration_builder: FunctionDeclarationBuilder | None = None,
    ) -> None:
        self._registry = registry or get_tool_registry()
        self._builder = declaration_builder or FunctionDeclarationBuilder(
            registry=self._registry,
            include_aliases=False,
        )
        self._tool_cache: dict[tuple[str, str], StructuredTool] = {}

    def to_structured_tool(self, tool_id: str, action_id: str) -> StructuredTool:
        """Convert a registered (tool_id, action_id) into a metadata-preserving StructuredTool."""
        cache_key = (tool_id, action_id)
        cached = self._tool_cache.get(cache_key)
        if cached is not None:
            return cached

        tool_def, action_def = self._registry.validate_tool_action(tool_id, action_id)
        policy = self._registry.get_approval_policy(tool_id, action_id)
        func_name = self._builder.make_function_name(tool_def.tool_id, action_def.action_id)

        args_schema = _build_pydantic_args_schema(
            f"{func_name}_Args",
            action_def.input_schema.fields,
            set(action_def.required_parameters),
        )

        lc_tool = StructuredTool.from_function(
            func=_blocked_direct_execution,
            name=func_name,
            description=action_def.description,
            args_schema=args_schema,
            metadata={
                "tool_id": tool_def.tool_id,
                "action_id": action_def.action_id,
                "risk_level": policy.risk_level.value,
                "requires_approval": policy.requires_approval,
                "implementation_status": tool_def.implementation_status.value,
                "required_parameters": list(action_def.required_parameters),
                "required_permissions": list(action_def.required_permissions),
            },
        )
        self._tool_cache[cache_key] = lc_tool
        return lc_tool

    def build_tools_for_pairs(
        self,
        pairs: list[tuple[str, str]],
    ) -> list[StructuredTool]:
        """Build ordered LangChain StructuredTool instances for candidate (tool_id, action_id) pairs."""
        tools: list[StructuredTool] = []
        seen: set[str] = set()
        for tool_id, action_id in pairs:
            lc_tool = self.to_structured_tool(tool_id, action_id)
            if lc_tool.name not in seen:
                seen.add(lc_tool.name)
                tools.append(lc_tool)
        return tools

    def build_all_tools(self) -> list[StructuredTool]:
        """Convert all canonical actions in ToolRegistry into LangChain StructuredTools."""
        pairs: list[tuple[str, str]] = []
        for tool in self._registry.list_tools():
            for action in self._registry.list_actions(tool.tool_id, include_aliases=False):
                pairs.append((tool.tool_id, action.action_id))
        return self.build_tools_for_pairs(pairs)
