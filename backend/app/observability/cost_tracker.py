from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class ModelPricingRate:
    """Configurable reference USD per 1,000,000 token rates (ESTIMATES only, not invoices)."""

    model_pattern: str
    input_usd_per_1m: float
    output_usd_per_1m: float
    embedding_usd_per_1m: float = 0.0


# Configurable local estimation rates (never claim as billing invoices)
DEFAULT_PRICING_TABLE: tuple[ModelPricingRate, ...] = (
    ModelPricingRate("gemini-2.5-flash", input_usd_per_1m=0.15, output_usd_per_1m=0.60),
    ModelPricingRate("gemini-2.5-pro", input_usd_per_1m=1.25, output_usd_per_1m=10.00),
    ModelPricingRate("gemini-2.0-flash", input_usd_per_1m=0.10, output_usd_per_1m=0.40),
    ModelPricingRate("gemini-embedding-001", input_usd_per_1m=0.0, output_usd_per_1m=0.0, embedding_usd_per_1m=0.15),
)


@dataclass(frozen=True)
class CostEstimate:
    model_identifier: str
    estimated_cost_usd: float
    pricing_version: str
    is_estimate_only: bool = True
    disclaimer: str = "Estimated cost using configured reference rates; not an official provider invoice."


class CostTracker:
    """Computes configurable estimated LLM & embedding costs cleanly."""

    @staticmethod
    def resolve_rate(model_identifier: str) -> ModelPricingRate:
        lower = (model_identifier or "").lower()
        for rate in DEFAULT_PRICING_TABLE:
            if rate.model_pattern in lower:
                return rate
        return ModelPricingRate(model_identifier or "default", input_usd_per_1m=0.15, output_usd_per_1m=0.60, embedding_usd_per_1m=0.15)

    @classmethod
    def estimate_cost(
        cls,
        *,
        model_identifier: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        embedding_tokens: int = 0,
    ) -> CostEstimate:
        settings = get_settings()
        if "mock" in (model_identifier or "").lower() or "fake" in (model_identifier or "").lower():
            return CostEstimate(
                model_identifier=model_identifier,
                estimated_cost_usd=0.0,
                pricing_version=settings.PRICING_EFFECTIVE_DATE,
            )

        rate = cls.resolve_rate(model_identifier)
        cost = (
            (max(0, input_tokens) / 1_000_000.0) * rate.input_usd_per_1m
            + (max(0, output_tokens) / 1_000_000.0) * rate.output_usd_per_1m
            + (max(0, embedding_tokens) / 1_000_000.0) * rate.embedding_usd_per_1m
        )
        return CostEstimate(
            model_identifier=model_identifier,
            estimated_cost_usd=round(cost, 8),
            pricing_version=settings.PRICING_EFFECTIVE_DATE,
        )
