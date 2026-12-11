import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.ai.langchain_engine.model_factory import LangChainModelFactory
from app.ai.langchain_engine.output_adapter import OutputAdapter
from app.ai.memory.policies import redact_secret_text, sanitize_memory_dict


def estimate_tokens(text: str) -> int:
    """Deterministic ~4-chars-per-token estimate for budget enforcement."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


class ConversationSummarizer:
    """Summarizes long conversations while deterministically preserving confirmed facts."""

    def __init__(
        self,
        model_factory: LangChainModelFactory | None = None,
        output_adapter: OutputAdapter | None = None,
    ) -> None:
        self._factory = model_factory
        self._outputs = output_adapter or OutputAdapter()

    @staticmethod
    def should_summarize(
        messages: list[dict[str, Any]],
        *,
        summarization_threshold: int = 15,
        max_context_tokens: int = 6000,
    ) -> bool:
        if len(messages) >= summarization_threshold:
            return True
        total_tok = sum(estimate_tokens(str(m.get("content", ""))) for m in messages)
        return total_tok > int(max_context_tokens * 0.75)

    async def summarize(
        self,
        *,
        messages: list[dict[str, Any]],
        current_objective: str | None,
        confirmed_parameters: dict[str, Any],
        pending_clarifications: list[str],
        selected_tools: list[str],
        use_llm: bool = False,
    ) -> tuple[str, dict[str, Any]]:
        """Produce a concise summary and anchor confirmed facts unchanged."""
        preserved_facts = sanitize_memory_dict(
            {
                "current_objective": current_objective or "",
                "confirmed_parameters": dict(confirmed_parameters),
                "unresolved_clarifications": list(pending_clarifications),
                "selected_tools": list(selected_tools),
            }
        )

        # Deterministic extractive baseline (always safe, never alters confirmed params)
        recent_snippets = [
            f"{m.get('role', 'user')}: {redact_secret_text(str(m.get('content', '')))[:140]}"
            for m in messages[-6:]
        ]
        summary_text = (
            f"Objective: {current_objective or 'Workflow automation planning'}. "
            f"Confirmed parameters: {json.dumps(confirmed_parameters)}. "
            f"Pending clarifications: {len(pending_clarifications)}. "
            f"Recent highlights: {' | '.join(recent_snippets)}"
        )

        if use_llm and self._factory is not None:
            try:
                model = self._factory.get_chat_model()
                sys_msg = SystemMessage(
                    content=(
                        "Summarize the conversation concisely in 2-4 sentences. "
                        "NEVER alter, omit, or guess confirmed parameters or unresolved clarification questions."
                    )
                )
                human_msg = HumanMessage(
                    content=(
                        f"Confirmed facts (immutable): {json.dumps(preserved_facts)}\n"
                        f"Messages to summarize: {json.dumps(recent_snippets)}"
                    )
                )
                ai_msg = await model.ainvoke([sys_msg, human_msg])
                llm_txt = redact_secret_text(self._outputs.extract_text(ai_msg))
                if llm_txt:
                    summary_text = (
                        f"{llm_txt} [Preserved parameters: {json.dumps(confirmed_parameters)}; "
                        f"Pending clarifications: {json.dumps(pending_clarifications)}]"
                    )
            except Exception:
                # Fallback to deterministic summary on provider failure
                pass

        return summary_text, preserved_facts
