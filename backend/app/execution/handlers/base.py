from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class HandlerExecutionResult:
    """Typed output produced by an execution handler."""

    output: dict[str, Any] = field(default_factory=dict)
    is_simulated: bool = False
    external_execution: bool = False
    is_idempotent: bool = True


class ExecutionHandler(ABC):
    """Common interface for all local deterministic and simulated external handlers."""

    @abstractmethod
    def supports(self, tool: str, action: str) -> bool:
        """Return True if this handler can execute the given (tool, action) pair."""

    @abstractmethod
    def execute(self, tool: str, action: str, arguments: dict[str, Any]) -> HandlerExecutionResult:
        """Execute action safely with validated arguments and return typed output."""
