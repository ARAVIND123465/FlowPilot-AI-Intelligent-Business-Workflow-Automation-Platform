from typing import Any

from langchain_core.messages import AIMessage
from pydantic import BaseModel

from app.schemas.llm import LLMUsageSchema


class OutputAdapter:
    """Normalizes LangChain AIMessages and structured outputs into FlowPilot schemas."""

    @staticmethod
    def extract_text(message: AIMessage | str | Any) -> str:
        """Extract clean plain text from an AIMessage or string response."""
        if isinstance(message, str):
            return message.strip()

        content = getattr(message, "content", None)
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str) and item.strip():
                    parts.append(item.strip())
                elif isinstance(item, dict) and isinstance(item.get("text"), str):
                    txt = item["text"].strip()
                    if txt:
                        parts.append(txt)
            return "\n".join(parts).strip()
        return ""

    @staticmethod
    def extract_usage(message: Any) -> LLMUsageSchema | None:
        """Extract normalized input/output token counts from a LangChain AIMessage."""
        if message is None:
            return None

        usage_meta = getattr(message, "usage_metadata", None)
        if isinstance(usage_meta, dict):
            in_tok = usage_meta.get("input_tokens")
            out_tok = usage_meta.get("output_tokens")
            if in_tok is not None or out_tok is not None:
                return LLMUsageSchema(
                    input_tokens=int(in_tok) if in_tok is not None else None,
                    output_tokens=int(out_tok) if out_tok is not None else None,
                )

        resp_meta = getattr(message, "response_metadata", None)
        if isinstance(resp_meta, dict):
            meta_usage = resp_meta.get("usage_metadata") or resp_meta.get("token_usage")
            if isinstance(meta_usage, dict):
                in_tok = meta_usage.get("prompt_token_count") or meta_usage.get("input_tokens")
                out_tok = meta_usage.get("candidates_token_count") or meta_usage.get("output_tokens")
                if in_tok is not None or out_tok is not None:
                    return LLMUsageSchema(
                        input_tokens=int(in_tok) if in_tok is not None else None,
                        output_tokens=int(out_tok) if out_tok is not None else None,
                    )

        return None

    @staticmethod
    def merge_usage(a: LLMUsageSchema | None, b: LLMUsageSchema | None) -> LLMUsageSchema | None:
        if a is None:
            return b
        if b is None:
            return a
        return LLMUsageSchema(
            input_tokens=(a.input_tokens or 0) + (b.input_tokens or 0),
            output_tokens=(a.output_tokens or 0) + (b.output_tokens or 0),
        )

    @staticmethod
    def unwrap_structured_result(
        result: Any,
        schema_cls: type[BaseModel],
    ) -> tuple[BaseModel, Any, Exception | None]:
        """Unpack LangChain with_structured_output(..., include_raw=True) responses."""
        if isinstance(result, dict) and ("parsed" in result or "raw" in result):
            raw_msg = result.get("raw")
            parsed = result.get("parsed")
            parsing_error = result.get("parsing_error")
            if parsed is not None and not isinstance(parsed, schema_cls):
                parsed = schema_cls.model_validate(parsed)
            return parsed, raw_msg, parsing_error

        if isinstance(result, schema_cls):
            return result, None, None

        return schema_cls.model_validate(result), None, None
