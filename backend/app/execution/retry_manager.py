import asyncio
import time
from dataclasses import dataclass

from app.execution.policies import EXTERNAL_PLANNED_TOOLS


class RetryableExecutionError(Exception):
    """Transient local failure eligible for bounded exponential retry."""


class NonRetryableExecutionError(Exception):
    """Permanent validation, policy, or non-idempotent failure that must not retry."""

    def __init__(self, category: str, message: str) -> None:
        super().__init__(message)
        self.category = category
        self.message = message


@dataclass(frozen=True)
class RetryDecision:
    should_retry: bool
    delay_seconds: float
    reason: str


class RetryManager:
    """Enforces bounded exponential backoff and strict external non-idempotency safety."""

    @staticmethod
    def evaluate_retry(
        *,
        tool: str,
        is_idempotent: bool,
        supports_retry: bool,
        attempt_count: int,
        max_attempts: int,
        base_backoff_seconds: int,
        error: Exception,
    ) -> RetryDecision:
        if isinstance(error, NonRetryableExecutionError):
            return RetryDecision(False, 0.0, f"Non-retryable error ({error.category}).")

        if tool in EXTERNAL_PLANNED_TOOLS and not is_idempotent:
            return RetryDecision(
                False,
                0.0,
                "External non-idempotent actions are never retried automatically after ambiguous failures.",
            )

        if not supports_retry or attempt_count >= max_attempts:
            return RetryDecision(False, 0.0, "Retry policy exhausted or disabled.")

        delay = min(float(max(1, base_backoff_seconds)) * (2 ** (attempt_count - 1)), 16.0)
        return RetryDecision(True, delay, f"Scheduled exponential backoff retry attempt {attempt_count + 1}/{max_attempts}.")

    @staticmethod
    def sleep_backoff(seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)

    @staticmethod
    async def async_sleep_backoff(seconds: float) -> None:
        if seconds > 0:
            await asyncio.sleep(seconds)
