import logging
import time
import uuid
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from app.schemas.langchain import LangChainObservabilityMetadata
from app.schemas.llm import LLMUsageSchema

logger = logging.getLogger(__name__)


class FlowPilotObservabilityCallback(BaseCallbackHandler):
    """Safe local LangChain callback handler tracking non-sensitive execution metrics."""

    def __init__(self, *, chain_name: str, request_id: str | None = None) -> None:
        super().__init__()
        self.request_id = request_id or f"lc_{uuid.uuid4().hex[:12]}"
        self.chain_name = chain_name
        self._start_time = time.perf_counter()
        self.model_invocation_count = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.has_usage = False
        self.selected_tools: list[str] = []
        self.validation_status: str = "pending"
        self.error_category: str | None = None

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[Any]],
        **kwargs: Any,
    ) -> None:
        self.model_invocation_count += 1

    def on_llm_start(
        self,
        serialized: dict[str, Any],
        prompts: list[str],
        **kwargs: Any,
    ) -> None:
        self.model_invocation_count += 1

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        for gen_list in response.generations:
            for gen in gen_list:
                msg = getattr(gen, "message", None)
                usage_meta = getattr(msg, "usage_metadata", None) if msg is not None else None
                if isinstance(usage_meta, dict):
                    self.has_usage = True
                    self.input_tokens += int(usage_meta.get("input_tokens") or 0)
                    self.output_tokens += int(usage_meta.get("output_tokens") or 0)

        llm_out = response.llm_output or {}
        if not self.has_usage and isinstance(llm_out, dict):
            tok_usage = llm_out.get("token_usage") or llm_out.get("usage_metadata")
            if isinstance(tok_usage, dict):
                self.has_usage = True
                self.input_tokens += int(tok_usage.get("input_tokens") or tok_usage.get("prompt_token_count") or 0)
                self.output_tokens += int(tok_usage.get("output_tokens") or tok_usage.get("candidates_token_count") or 0)

    def on_llm_error(self, error: BaseException, **kwargs: Any) -> None:
        self.error_category = type(error).__name__

    def on_chain_error(self, error: BaseException, **kwargs: Any) -> None:
        if self.error_category is None:
            self.error_category = type(error).__name__

    def record_usage_fallback(self, usage: LLMUsageSchema | None) -> None:
        """Record usage when a mocked/synthetic chat model bypasses BaseCallbackHandler hooks."""
        if not self.has_usage and usage is not None:
            self.has_usage = True
            self.input_tokens = usage.input_tokens or 0
            self.output_tokens = usage.output_tokens or 0

    def finalize(self, *, validation_status: str | None = None, selected_tools: list[str] | None = None) -> LangChainObservabilityMetadata:
        if validation_status is not None:
            self.validation_status = validation_status
        if selected_tools is not None:
            self.selected_tools = sorted(set(selected_tools))

        latency_ms = round((time.perf_counter() - self._start_time) * 1000, 2)
        usage_schema = (
            LLMUsageSchema(input_tokens=self.input_tokens, output_tokens=self.output_tokens)
            if self.has_usage
            else None
        )

        logger.info(
            "langchain_chain_completed request_id=%s chain=%s invocations=%d latency_ms=%.2f selected_tools=%s validation_status=%s error_category=%s",
            self.request_id,
            self.chain_name,
            self.model_invocation_count,
            latency_ms,
            self.selected_tools,
            self.validation_status,
            self.error_category,
        )

        return LangChainObservabilityMetadata(
            request_id=self.request_id,
            chain_name=self.chain_name,
            model_invocation_count=self.model_invocation_count,
            latency_ms=latency_ms,
            usage=usage_schema,
            selected_tools=self.selected_tools,
            validation_status=self.validation_status,
            error_category=self.error_category,
        )
