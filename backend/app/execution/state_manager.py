from enum import Enum


class ExecutionStatus(str, Enum):
    """Authoritative workflow execution lifecycle states."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class StepStatus(str, Enum):
    """Individual workflow step execution lifecycle states."""

    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"
    CANCELLED = "cancelled"


TERMINAL_EXECUTION_STATUSES: frozenset[ExecutionStatus] = frozenset(
    {
        ExecutionStatus.COMPLETED,
        ExecutionStatus.PARTIALLY_COMPLETED,
        ExecutionStatus.FAILED,
        ExecutionStatus.CANCELLED,
        ExecutionStatus.TIMED_OUT,
    }
)

TERMINAL_STEP_STATUSES: frozenset[StepStatus] = frozenset(
    {
        StepStatus.COMPLETED,
        StepStatus.FAILED,
        StepStatus.SKIPPED,
        StepStatus.CANCELLED,
    }
)

ALLOWED_EXECUTION_TRANSITIONS: dict[ExecutionStatus, frozenset[ExecutionStatus]] = {
    ExecutionStatus.PENDING: frozenset(
        {
            ExecutionStatus.QUEUED,
            ExecutionStatus.RUNNING,
            ExecutionStatus.WAITING_FOR_APPROVAL,
            ExecutionStatus.FAILED,
            ExecutionStatus.CANCELLED,
        }
    ),
    ExecutionStatus.QUEUED: frozenset(
        {
            ExecutionStatus.RUNNING,
            ExecutionStatus.CANCELLED,
            ExecutionStatus.FAILED,
            ExecutionStatus.TIMED_OUT,
        }
    ),
    ExecutionStatus.RUNNING: frozenset(
        {
            ExecutionStatus.WAITING_FOR_APPROVAL,
            ExecutionStatus.COMPLETED,
            ExecutionStatus.PARTIALLY_COMPLETED,
            ExecutionStatus.FAILED,
            ExecutionStatus.CANCELLED,
            ExecutionStatus.TIMED_OUT,
        }
    ),
    ExecutionStatus.WAITING_FOR_APPROVAL: frozenset(
        {
            ExecutionStatus.QUEUED,
            ExecutionStatus.RUNNING,
            ExecutionStatus.CANCELLED,
            ExecutionStatus.TIMED_OUT,
            ExecutionStatus.FAILED,
        }
    ),
    ExecutionStatus.COMPLETED: frozenset(),
    ExecutionStatus.PARTIALLY_COMPLETED: frozenset(),
    ExecutionStatus.FAILED: frozenset(),
    ExecutionStatus.CANCELLED: frozenset(),
    ExecutionStatus.TIMED_OUT: frozenset(),
}

ALLOWED_STEP_TRANSITIONS: dict[StepStatus, frozenset[StepStatus]] = {
    StepStatus.PENDING: frozenset(
        {
            StepStatus.READY,
            StepStatus.SKIPPED,
            StepStatus.CANCELLED,
            StepStatus.FAILED,
        }
    ),
    StepStatus.READY: frozenset(
        {
            StepStatus.RUNNING,
            StepStatus.WAITING_FOR_APPROVAL,
            StepStatus.SKIPPED,
            StepStatus.CANCELLED,
            StepStatus.FAILED,
        }
    ),
    StepStatus.RUNNING: frozenset(
        {
            StepStatus.COMPLETED,
            StepStatus.FAILED,
            StepStatus.RETRYING,
            StepStatus.WAITING_FOR_APPROVAL,
            StepStatus.CANCELLED,
        }
    ),
    StepStatus.RETRYING: frozenset(
        {
            StepStatus.RUNNING,
            StepStatus.FAILED,
            StepStatus.CANCELLED,
        }
    ),
    StepStatus.WAITING_FOR_APPROVAL: frozenset(
        {
            StepStatus.READY,
            StepStatus.RUNNING,
            StepStatus.FAILED,
            StepStatus.SKIPPED,
            StepStatus.CANCELLED,
        }
    ),
    StepStatus.COMPLETED: frozenset(),
    StepStatus.FAILED: frozenset(),
    StepStatus.SKIPPED: frozenset(),
    StepStatus.CANCELLED: frozenset(),
}


class InvalidStateTransitionError(Exception):
    """Raised when code attempts an illegal workflow execution or step transition."""


def assert_execution_transition(current: str, target: str) -> None:
    cur_enum = ExecutionStatus(current)
    tgt_enum = ExecutionStatus(target)
    if cur_enum == tgt_enum:
        return
    if tgt_enum not in ALLOWED_EXECUTION_TRANSITIONS[cur_enum]:
        raise InvalidStateTransitionError(
            f"Illegal execution transition: {cur_enum.value} -> {tgt_enum.value}"
        )


def assert_step_transition(current: str, target: str) -> None:
    cur_enum = StepStatus(current)
    tgt_enum = StepStatus(target)
    if cur_enum == tgt_enum:
        return
    if tgt_enum not in ALLOWED_STEP_TRANSITIONS[cur_enum]:
        raise InvalidStateTransitionError(
            f"Illegal step transition: {cur_enum.value} -> {tgt_enum.value}"
        )
