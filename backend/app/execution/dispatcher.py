from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any

from app.ai.tool_calling.call_validator import ToolCallValidator
from app.ai.tools.registry import ToolRegistry, ToolRegistryError, get_tool_registry
from app.core.config import Settings, get_settings
from app.execution.handlers import (
    ExecutionHandler,
    HandlerExecutionResult,
    LocalDataValidationHandler,
    LocalFileExecutionHandler,
    LocalReportGeneratorHandler,
    SimulatedExternalHandler,
)
from app.execution.policies import ensure_local_execution_policy
from app.execution.retry_manager import (
    NonRetryableExecutionError,
    RetryableExecutionError,
)
from app.schemas.tool_calling import ProposedFunctionCall, ToolCallStatus


class ExecutionDispatcher:
    """Validates tool/action & arguments, resolves handler, and runs step within timeout ceiling."""

    def __init__(
        self,
        *,
        registry: ToolRegistry | None = None,
        call_validator: ToolCallValidator | None = None,
        handlers: list[ExecutionHandler] | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._registry = registry or get_tool_registry()
        self._validator = call_validator or ToolCallValidator(registry=self._registry)
        self._settings = settings or get_settings()
        self._handlers: list[ExecutionHandler] = handlers or [
            LocalFileExecutionHandler(),
            LocalDataValidationHandler(),
            LocalReportGeneratorHandler(),
            SimulatedExternalHandler(),
        ]

    def resolve_handler(self, tool: str, action: str) -> ExecutionHandler:
        for h in self._handlers:
            if h.supports(tool, action):
                return h
        raise NonRetryableExecutionError(
            "UNSUPPORTED_HANDLER",
            f"No execution handler registered for '{tool}.{action}'.",
        )

    def validate_tool_action(self, tool: str, action: str, arguments: dict[str, Any]) -> tuple[bool, bool]:
        """Validate against ToolRegistry & schema; return (supports_retry, is_idempotent)."""
        try:
            _, action_def = self._registry.validate_tool_action(tool, action)
        except ToolRegistryError as exc:
            raise NonRetryableExecutionError("UNSUPPORTED_TOOL", exc.message) from exc

        clean_schema_args = {
            k: v for k, v in arguments.items() if not k.startswith("_runtime_")
        }
        # Filter out internal runtime-forwarded row payloads before validating against ToolRegistry schema
        val = self._validator.validate_call(
            ProposedFunctionCall(
                call_id="exec_val",
                function_name=f"{tool}_{action}",
                tool_id=tool,
                action_id=action,
                arguments=clean_schema_args,
            )
        )
        if val.status == ToolCallStatus.UNSUPPORTED:
            raise NonRetryableExecutionError("UNSUPPORTED_OPERATION", "; ".join(val.issues) or "Unsupported operation.")
        if val.status == ToolCallStatus.FAILED:
            raise NonRetryableExecutionError("INVALID_STEP_ARGUMENTS", "; ".join(val.issues) or "Invalid arguments.")

        return bool(action_def.supports_retry), bool(action_def.is_idempotent)

    def dispatch_step(
        self,
        *,
        tool: str,
        action: str,
        arguments: dict[str, Any],
        timeout_seconds: float | None = None,
    ) -> HandlerExecutionResult:
        ensure_local_execution_policy(settings=self._settings)
        handler = self.resolve_handler(tool, action)
        eff_timeout = float(timeout_seconds or self._settings.WORKFLOW_STEP_TIMEOUT_SECONDS)

        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(handler.execute, tool, action, arguments)
            try:
                result = fut.result(timeout=eff_timeout)
            except FuturesTimeoutError as exc:
                raise RetryableExecutionError(
                    f"Step handler '{tool}.{action}' exceeded timeout of {eff_timeout}s."
                ) from exc
            except (NonRetryableExecutionError, RetryableExecutionError):
                raise
            except (OSError, IOError, TimeoutError) as exc:
                raise RetryableExecutionError(f"Transient I/O error in '{tool}.{action}': {exc}") from exc
            except Exception as exc:
                raise NonRetryableExecutionError("HANDLER_EXECUTION_ERROR", str(exc)) from exc

        if result.external_execution:
            raise NonRetryableExecutionError(
                "EXTERNAL_EXECUTION_BLOCKED",
                "Real external execution is blocked until production readiness gates are satisfied.",
            )
        return result
