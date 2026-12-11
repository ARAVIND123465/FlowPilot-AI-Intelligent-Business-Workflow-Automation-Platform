import json
from dataclasses import dataclass, field

from app.ai.base import LLMFunctionTurnResult
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.schemas.tool_calling import ProposedFunctionCall


@dataclass(frozen=True, slots=True)
class MalformedFunctionCall:
    """Represents a proposed function call whose arguments could not be parsed cleanly."""

    call_id: str | None
    function_name: str
    error: str


@dataclass(frozen=True, slots=True)
class ParsedFunctionTurn:
    """Normalized parse result of a single native LLM function-calling turn."""

    text: str | None
    proposed_calls: list[ProposedFunctionCall] = field(default_factory=list)
    malformed_calls: list[MalformedFunctionCall] = field(default_factory=list)
    is_empty: bool = False


class FunctionCallParser:
    """Extracts proposed function calls and normal text from native provider turn results."""

    def __init__(self, declaration_builder: FunctionDeclarationBuilder | None = None) -> None:
        self._builder = declaration_builder or FunctionDeclarationBuilder()

    def parse(self, turn_result: LLMFunctionTurnResult) -> ParsedFunctionTurn:
        """Parse single/multiple function calls, malformed args, text, and empty responses."""
        if turn_result.is_empty and not turn_result.function_calls and not turn_result.text:
            return ParsedFunctionTurn(text=None, is_empty=True)

        proposed: list[ProposedFunctionCall] = []
        malformed: list[MalformedFunctionCall] = []

        for raw_call in turn_result.function_calls:
            func_name = raw_call.name.strip()
            resolved = self._builder.resolve(func_name)
            tool_id, action_id = resolved if resolved is not None else (None, None)

            raw_args = raw_call.arguments
            if raw_args is None:
                parsed_args: dict = {}
            elif isinstance(raw_args, dict):
                parsed_args = dict(raw_args)
            elif isinstance(raw_args, str):
                try:
                    loaded = json.loads(raw_args)
                except json.JSONDecodeError as exc:
                    malformed.append(
                        MalformedFunctionCall(
                            call_id=raw_call.call_id,
                            function_name=func_name,
                            error=f"Malformed JSON arguments: {exc.msg}.",
                        )
                    )
                    continue
                if not isinstance(loaded, dict):
                    malformed.append(
                        MalformedFunctionCall(
                            call_id=raw_call.call_id,
                            function_name=func_name,
                            error="Function call arguments must decode to a JSON object.",
                        )
                    )
                    continue
                parsed_args = loaded
            else:
                malformed.append(
                    MalformedFunctionCall(
                        call_id=raw_call.call_id,
                        function_name=func_name,
                        error="Function call arguments must be an object/dictionary.",
                    )
                )
                continue

            proposed.append(
                ProposedFunctionCall(
                    call_id=raw_call.call_id,
                    function_name=func_name,
                    arguments=parsed_args,
                    tool_id=tool_id,
                    action_id=action_id,
                )
            )

        cleaned_text = turn_result.text.strip() if isinstance(turn_result.text, str) and turn_result.text.strip() else None
        is_empty = cleaned_text is None and not proposed and not malformed

        return ParsedFunctionTurn(
            text=cleaned_text,
            proposed_calls=proposed,
            malformed_calls=malformed,
            is_empty=is_empty,
        )
