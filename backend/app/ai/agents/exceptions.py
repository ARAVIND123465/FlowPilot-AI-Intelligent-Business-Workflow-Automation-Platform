from app.ai.base import LLMError


class AgentExecutionError(LLMError):
    """Base safe exception for FlowPilot LangGraph agent execution errors."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 500,
        code: str = "AGENT_EXECUTION_ERROR",
    ) -> None:
        super().__init__(status_code=status_code, code=code, message=message)


class AgentInvalidInputError(AgentExecutionError):
    """Raised when an instruction violates input validation bounds."""

    def __init__(self, message: str = "User instruction must not be empty.") -> None:
        super().__init__(status_code=422, code="INVALID_AGENT_INPUT", message=message)


class AgentLimitExceededError(AgentExecutionError):
    """Raised when graph recursion or execution safety limits are exceeded."""

    def __init__(
        self,
        message: str = "Agent execution stopped safely after reaching the configured limit.",
    ) -> None:
        super().__init__(status_code=500, code="AGENT_LIMIT_EXCEEDED", message=message)


class AgentStateTransitionError(AgentExecutionError):
    """Raised when an invalid state transition is detected."""

    def __init__(self, source: str, target: str) -> None:
        super().__init__(
            status_code=500,
            code="INVALID_STATE_TRANSITION",
            message=f"Invalid agent state transition from '{source}' to '{target}'.",
        )
