from app.ai.tool_calling.call_validator import ToolCallValidator
from app.ai.tool_calling.simulator import SIMULATION_HANDLERS, SimulationHandler
from app.schemas.tool_calling import (
    ProposedFunctionCall,
    ToolCallStatus,
    ToolExecutionResult,
)


class ToolDispatcher:
    """Controlled dispatcher routing validated function calls only to allowlisted simulators."""

    def __init__(
        self,
        call_validator: ToolCallValidator | None = None,
        handlers: dict[str, SimulationHandler] | None = None,
    ) -> None:
        self._validator = call_validator or ToolCallValidator()
        self._handlers = handlers if handlers is not None else SIMULATION_HANDLERS

    def dispatch(self, call: ProposedFunctionCall) -> ToolExecutionResult:
        """Validate a proposed call and execute its simulation handler if eligible."""
        validation = self._validator.validate_call(call)

        if not validation.can_simulate:
            error_msg = "; ".join(validation.issues) if validation.issues else "Function call did not pass validation."
            return ToolExecutionResult(
                call_id=call.call_id,
                function_name=call.function_name,
                tool_id=validation.tool_id,
                action_id=validation.action_id,
                arguments=call.arguments,
                status=validation.status,
                validation=validation,
                simulated_output=None,
                error=error_msg,
                external_execution=False,
            )

        canonical_key = (
            f"{validation.tool_id}_{validation.action_id}"
            if validation.tool_id and validation.action_id
            else call.function_name
        )
        handler = self._handlers.get(canonical_key)
        if handler is None:
            unsupported_val = validation.model_copy(
                update={
                    "status": ToolCallStatus.UNSUPPORTED,
                    "is_valid": False,
                    "can_simulate": False,
                    "issues": [
                        f"No allowlisted simulation handler registered for '{canonical_key}'."
                    ],
                }
            )
            return ToolExecutionResult(
                call_id=call.call_id,
                function_name=call.function_name,
                tool_id=validation.tool_id,
                action_id=validation.action_id,
                arguments=call.arguments,
                status=ToolCallStatus.UNSUPPORTED,
                validation=unsupported_val,
                simulated_output=None,
                error=unsupported_val.issues[0],
                external_execution=False,
            )

        simulated_output = handler(call.arguments)
        final_status = (
            ToolCallStatus.APPROVAL_REQUIRED
            if validation.status == ToolCallStatus.APPROVAL_REQUIRED
            else ToolCallStatus.SIMULATED
        )

        return ToolExecutionResult(
            call_id=call.call_id,
            function_name=call.function_name,
            tool_id=validation.tool_id,
            action_id=validation.action_id,
            arguments=call.arguments,
            status=final_status,
            validation=validation,
            simulated_output=simulated_output,
            error=None,
            external_execution=False,
        )
