import asyncio
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.ai.base import (
    BaseLLMProvider,
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMEmptyResponseError,
    LLMFunctionCallCandidate,
    LLMFunctionTurnRequest,
    LLMFunctionTurnResult,
    LLMGenerationRequest,
    LLMGenerationResult,
    LLMInvalidRequestError,
    LLMNetworkError,
    LLMRateLimitError,
    LLMServiceUnavailableError,
    LLMTimeoutError,
    LLMUsage,
)
from app.ai.config import LLMConfig


class GeminiLLMClient(BaseLLMProvider):
    """Google Gemini LLM implementation backed by the official google-genai SDK."""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self._client: genai.Client | None = None

    @property
    def provider_name(self) -> str:
        return "gemini"

    def _get_client(self) -> genai.Client:
        """Lazily initialize and reuse a single genai.Client instance."""
        if not self._config.api_key:
            raise LLMConfigurationError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in backend/.env."
            )

        if self._client is None:
            timeout_ms = max(1000, int(self._config.timeout_seconds * 1000))
            self._client = genai.Client(
                api_key=self._config.api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
        return self._client

    def _build_generation_config(
        self,
        request: LLMGenerationRequest,
    ) -> types.GenerateContentConfig:
        temperature = (
            request.temperature
            if request.temperature is not None
            else self._config.temperature
        )
        max_output_tokens = (
            request.max_output_tokens
            if request.max_output_tokens is not None
            else self._config.max_output_tokens
        )

        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        }
        if request.system_instruction:
            config_kwargs["system_instruction"] = request.system_instruction

        if request.response_mime_type:
            config_kwargs["response_mime_type"] = request.response_mime_type

        if request.response_schema is not None:
            if not request.response_mime_type:
                config_kwargs["response_mime_type"] = "application/json"

            if isinstance(request.response_schema, type) and issubclass(
                request.response_schema, BaseModel
            ):
                config_kwargs["response_json_schema"] = (
                    request.response_schema.model_json_schema()
                )
            elif isinstance(request.response_schema, dict):
                config_kwargs["response_json_schema"] = request.response_schema
            else:
                config_kwargs["response_schema"] = request.response_schema

        return types.GenerateContentConfig(**config_kwargs)

    @staticmethod
    def _extract_usage(response: Any) -> LLMUsage | None:
        metadata = getattr(response, "usage_metadata", None)
        if metadata is None:
            return None

        input_tokens = getattr(metadata, "prompt_token_count", None)
        output_tokens = getattr(metadata, "candidates_token_count", None)
        total_tokens = getattr(metadata, "total_token_count", None)

        if input_tokens is None and output_tokens is None and total_tokens is None:
            return None

        return LLMUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    @staticmethod
    def _extract_text(response: Any) -> str:
        try:
            text_value = getattr(response, "text", None)
        except ValueError as exc:
            raise LLMEmptyResponseError(
                "The model response was blocked or contained no readable text."
            ) from exc

        if not isinstance(text_value, str) or not text_value.strip():
            raise LLMEmptyResponseError()

        return text_value.strip()

    @staticmethod
    def _map_api_error(exc: genai_errors.APIError) -> Exception:
        status_code = getattr(exc, "code", None)
        api_status = (getattr(exc, "status", None) or "").upper()
        api_message = (getattr(exc, "message", None) or "").lower()

        if status_code in (401, 403) or api_status in (
            "UNAUTHENTICATED",
            "PERMISSION_DENIED",
        ):
            return LLMAuthenticationError()

        if status_code == 429 or api_status == "RESOURCE_EXHAUSTED":
            return LLMRateLimitError()

        if (
            status_code in (500, 502, 503, 504)
            or api_status in ("UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED")
            or isinstance(exc, genai_errors.ServerError)
        ):
            return LLMServiceUnavailableError()

        if status_code == 404 or api_status == "NOT_FOUND" or (
            status_code == 400 and "model" in api_message
        ):
            return LLMInvalidRequestError(
                "The configured or requested Gemini model is invalid or unavailable."
            )

        if status_code == 400 or api_status == "INVALID_ARGUMENT":
            if "api key" in api_message or "api_key" in api_message:
                return LLMAuthenticationError()
            return LLMInvalidRequestError(
                "The generation request was rejected due to invalid parameters or model configuration."
            )

        return LLMServiceUnavailableError()

    async def _call_generate_content(
        self,
        *,
        model_name: str,
        contents: Any,
        generation_config: types.GenerateContentConfig,
    ) -> Any:
        client = self._get_client()
        try:
            return await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=generation_config,
                ),
                timeout=self._config.timeout_seconds,
            )
        except TimeoutError as exc:
            raise LLMTimeoutError() from exc
        except genai_errors.APIError as exc:
            raise self._map_api_error(exc) from exc
        except OSError as exc:
            raise LLMNetworkError() from exc
        except Exception as exc:
            exc_name = type(exc).__name__.lower()
            if "timeout" in exc_name:
                raise LLMTimeoutError() from exc
            if any(
                token in exc_name
                for token in ("connect", "network", "transport", "ssl", "dns")
            ):
                raise LLMNetworkError() from exc
            raise LLMServiceUnavailableError() from exc

    async def generate_text(
        self,
        request: LLMGenerationRequest,
    ) -> LLMGenerationResult:
        """Generate text asynchronously using the configured Gemini model."""
        model_name = (request.model or self._config.model).strip()
        if not model_name:
            raise LLMInvalidRequestError("No Gemini model name is configured.")

        generation_config = self._build_generation_config(request)
        response = await self._call_generate_content(
            model_name=model_name,
            contents=request.prompt,
            generation_config=generation_config,
        )

        text = self._extract_text(response)
        usage = self._extract_usage(response)

        return LLMGenerationResult(
            provider=self.provider_name,
            model=model_name,
            text=text,
            usage=usage,
        )

    async def generate_with_tools(
        self,
        request: LLMFunctionTurnRequest,
    ) -> LLMFunctionTurnResult:
        """Execute a native Gemini function-calling turn with automatic execution disabled."""
        model_name = (request.model or self._config.model).strip()
        if not model_name:
            raise LLMInvalidRequestError("No Gemini model name is configured.")

        sdk_declarations = [
            types.FunctionDeclaration(
                name=decl["name"],
                description=decl["description"],
                parameters_json_schema=decl["parameters"],
            )
            for decl in request.function_declarations
        ]

        temperature = (
            request.temperature
            if request.temperature is not None
            else self._config.temperature
        )
        max_output_tokens = (
            request.max_output_tokens
            if request.max_output_tokens is not None
            else self._config.max_output_tokens
        )

        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
            "automatic_function_calling": types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        }
        if sdk_declarations:
            config_kwargs["tools"] = [types.Tool(function_declarations=sdk_declarations)]
        if request.system_instruction:
            config_kwargs["system_instruction"] = request.system_instruction

        generation_config = types.GenerateContentConfig(**config_kwargs)

        # Build provider conversation contents while preserving prior Content turns
        history = list(request.conversation_state)
        if not history:
            history.append(
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=request.prompt)],
                )
            )
        if request.function_responses:
            response_parts = [
                types.Part.from_function_response(
                    name=fr.name,
                    response=fr.response,
                    id=fr.call_id,
                )
                for fr in request.function_responses
            ]
            history.append(types.Content(role="user", parts=response_parts))

        response = await self._call_generate_content(
            model_name=model_name,
            contents=history,
            generation_config=generation_config,
        )

        extracted_calls: list[LLMFunctionCallCandidate] = []
        text_chunks: list[str] = []

        candidates = getattr(response, "candidates", None)
        model_content = None
        if isinstance(candidates, (list, tuple)) and len(candidates) > 0:
            model_content = getattr(candidates[0], "content", None)

        parts = getattr(model_content, "parts", None) if model_content is not None else None
        if isinstance(parts, (list, tuple)):
            for part in parts:
                fc = getattr(part, "function_call", None)
                if fc is not None and getattr(fc, "name", None):
                    extracted_calls.append(
                        LLMFunctionCallCandidate(
                            name=str(fc.name),
                            arguments=getattr(fc, "args", None),
                            call_id=getattr(fc, "id", None),
                        )
                    )
                is_thought = bool(getattr(part, "thought", False))
                part_text = getattr(part, "text", None)
                if not is_thought and isinstance(part_text, str) and part_text.strip():
                    text_chunks.append(part_text.strip())
        else:
            # Support concise test mocks setting response.function_calls / response.text directly
            raw_calls = getattr(response, "function_calls", None)
            if isinstance(raw_calls, (list, tuple)):
                for fc in raw_calls:
                    fc_name = getattr(fc, "name", None)
                    if fc_name:
                        extracted_calls.append(
                            LLMFunctionCallCandidate(
                                name=str(fc_name),
                                arguments=getattr(fc, "args", None),
                                call_id=getattr(fc, "id", None),
                            )
                        )
            raw_text = getattr(response, "text", None)
            if isinstance(raw_text, str) and raw_text.strip():
                text_chunks.append(raw_text.strip())

        combined_text = "\n".join(text_chunks).strip() if text_chunks else None
        is_empty = not extracted_calls and not combined_text

        next_history = list(history)
        if model_content is not None:
            next_history.append(model_content)
        elif extracted_calls:
            # Synthesize Content turn when a mock response did not include candidates[0].content
            synth_parts = [
                types.Part.from_function_call(
                    name=c.name,
                    args=c.arguments if isinstance(c.arguments, dict) else {},
                )
                for c in extracted_calls
            ]
            next_history.append(types.Content(role="model", parts=synth_parts))

        return LLMFunctionTurnResult(
            provider=self.provider_name,
            model=model_name,
            text=combined_text,
            function_calls=extracted_calls,
            usage=self._extract_usage(response),
            conversation_state=next_history,
            is_empty=is_empty,
        )
