import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx2
from google.genai import errors as genai_errors

from app.ai.config import LLMConfig
from app.ai.gemini_client import GeminiLLMClient
from app.ai.llm_service import LLMService, get_llm_service
from app.core.config import Settings
from app.main import app


def make_mock_gemini_response(
    text: str | None = "Business workflow automation streamlines repetitive tasks.",
    input_tokens: int | None = 12,
    output_tokens: int | None = 45,
    raise_on_text: bool = False,
) -> MagicMock:
    response = MagicMock()
    if raise_on_text:
        type(response).text = property(
            lambda _self: (_ for _ in ()).throw(ValueError("Blocked by safety filters"))
        )
    else:
        response.text = text

    if input_tokens is None and output_tokens is None:
        response.usage_metadata = None
    else:
        response.usage_metadata = SimpleNamespace(
            prompt_token_count=input_tokens,
            candidates_token_count=output_tokens,
            total_token_count=(
                (input_tokens or 0) + (output_tokens or 0)
                if input_tokens is not None or output_tokens is not None
                else None
            ),
        )
    return response


class TestLLMApiIntegration(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        app.dependency_overrides.clear()
        get_llm_service.cache_clear()
        self.transport = httpx2.ASGITransport(app=app)
        self.client = httpx2.AsyncClient(
            transport=self.transport,
            base_url="http://testserver",
        )

    async def asyncTearDown(self) -> None:
        app.dependency_overrides.clear()
        get_llm_service.cache_clear()
        await self.client.aclose()

    def _override_with_gemini_mock(
        self,
        mock_generate_content: AsyncMock,
        *,
        api_key: str | None = "test-fake-key",
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 5.0,
    ) -> GeminiLLMClient:
        cfg = LLMConfig(
            provider="gemini",
            api_key=api_key,
            model=model,
            temperature=0.2,
            max_output_tokens=1024,
            timeout_seconds=timeout_seconds,
        )
        gemini_client = GeminiLLMClient(cfg)
        fake_sdk_client = MagicMock()
        fake_sdk_client.aio.models.generate_content = mock_generate_content
        gemini_client._client = fake_sdk_client
        service = LLMService(config=cfg, provider=gemini_client)
        app.dependency_overrides[get_llm_service] = lambda: service
        return gemini_client

    async def test_generate_success_and_client_reuse(self) -> None:
        mock_generate = AsyncMock(
            return_value=make_mock_gemini_response(
                text="Workflow automation connects business apps and removes manual steps.",
                input_tokens=14,
                output_tokens=32,
            )
        )
        cfg = LLMConfig(
            provider="gemini",
            api_key="test-fake-key",
            model="gemini-2.5-flash",
            temperature=0.2,
            max_output_tokens=1024,
            timeout_seconds=15.0,
        )

        with patch("app.ai.gemini_client.genai.Client") as mock_sdk_ctor:
            sdk_instance = MagicMock()
            sdk_instance.aio.models.generate_content = mock_generate
            mock_sdk_ctor.return_value = sdk_instance

            gemini_client = GeminiLLMClient(cfg)
            service = LLMService(config=cfg, provider=gemini_client)
            app.dependency_overrides[get_llm_service] = lambda: service

            resp1 = await self.client.post(
                "/api/v1/llm/generate",
                json={
                    "prompt": "Explain business workflow automation in simple English.",
                    "system_instruction": "Be concise.",
                },
            )
            resp2 = await self.client.post(
                "/api/v1/llm/generate",
                json={"prompt": "Summarize benefits in one sentence."},
            )

        self.assertEqual(resp1.status_code, 200)
        body = resp1.json()
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["provider"], "gemini")
        self.assertEqual(body["model"], "gemini-2.5-flash")
        self.assertEqual(
            body["response"],
            "Workflow automation connects business apps and removes manual steps.",
        )
        self.assertEqual(body["usage"], {"input_tokens": 14, "output_tokens": 32})

        self.assertEqual(resp2.status_code, 200)
        # Ensure genai.Client was constructed only once and reused across requests
        mock_sdk_ctor.assert_called_once()

    async def test_request_validation_rejects_empty_and_oversized_prompts(self) -> None:
        for invalid_payload in (
            {},
            {"prompt": ""},
            {"prompt": "   \n\t  "},
            {"prompt": "x" * 8001},
        ):
            resp = await self.client.post("/api/v1/llm/generate", json=invalid_payload)
            self.assertEqual(resp.status_code, 422)

    async def test_missing_api_key_returns_503_safely(self) -> None:
        cfg = LLMConfig(provider="gemini", api_key=None, model="gemini-2.5-flash")
        service = LLMService(config=cfg, provider=GeminiLLMClient(cfg))
        app.dependency_overrides[get_llm_service] = lambda: service

        resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Hello FlowPilot"},
        )
        self.assertEqual(resp.status_code, 503)
        detail = resp.json()["detail"]
        self.assertEqual(detail["code"], "LLM_NOT_CONFIGURED")

    async def test_invalid_credentials_returns_502_without_key_leak(self) -> None:
        api_err = genai_errors.APIError(
            403,
            {
                "error": {
                    "code": 403,
                    "message": "API key not valid: AIzaFakeKeySecret123",
                    "status": "PERMISSION_DENIED",
                }
            },
        )
        self._override_with_gemini_mock(AsyncMock(side_effect=api_err))

        resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test invalid credentials"},
        )
        self.assertEqual(resp.status_code, 502)
        body = resp.json()
        self.assertEqual(body["detail"]["code"], "LLM_AUTHENTICATION_ERROR")
        self.assertNotIn("AIzaFakeKeySecret123", resp.text)

    async def test_invalid_model_name_returns_400(self) -> None:
        api_err = genai_errors.APIError(
            404,
            {
                "error": {
                    "code": 404,
                    "message": "models/nonexistent is not found",
                    "status": "NOT_FOUND",
                }
            },
        )
        self._override_with_gemini_mock(
            AsyncMock(side_effect=api_err),
            model="nonexistent-model",
        )

        resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test invalid model"},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["code"], "LLM_INVALID_REQUEST")

    async def test_rate_limit_returns_429(self) -> None:
        api_err = genai_errors.APIError(
            429,
            {
                "error": {
                    "code": 429,
                    "message": "Quota exceeded",
                    "status": "RESOURCE_EXHAUSTED",
                }
            },
        )
        self._override_with_gemini_mock(AsyncMock(side_effect=api_err))

        resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test rate limit"},
        )
        self.assertEqual(resp.status_code, 429)
        self.assertEqual(resp.json()["detail"]["code"], "LLM_RATE_LIMIT")

    async def test_timeout_returns_504(self) -> None:
        async def slow_call(*_args, **_kwargs):
            await asyncio.sleep(0.2)
            return make_mock_gemini_response()

        self._override_with_gemini_mock(
            AsyncMock(side_effect=slow_call),
            timeout_seconds=0.02,
        )

        resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test timeout"},
        )
        self.assertEqual(resp.status_code, 504)
        self.assertEqual(resp.json()["detail"]["code"], "LLM_TIMEOUT")

    async def test_network_failure_and_service_unavailable(self) -> None:
        self._override_with_gemini_mock(
            AsyncMock(side_effect=OSError("Connection reset by peer"))
        )
        net_resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test network error"},
        )
        self.assertEqual(net_resp.status_code, 502)
        self.assertEqual(net_resp.json()["detail"]["code"], "LLM_NETWORK_ERROR")

        server_err = genai_errors.ServerError(
            503,
            {
                "error": {
                    "code": 503,
                    "message": "Service unavailable",
                    "status": "UNAVAILABLE",
                }
            },
        )
        self._override_with_gemini_mock(AsyncMock(side_effect=server_err))
        svc_resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test service unavailable"},
        )
        self.assertEqual(svc_resp.status_code, 503)
        self.assertEqual(
            svc_resp.json()["detail"]["code"], "LLM_SERVICE_UNAVAILABLE"
        )

    async def test_empty_or_blocked_model_response_returns_502(self) -> None:
        self._override_with_gemini_mock(
            AsyncMock(
                return_value=make_mock_gemini_response(
                    text="   ",
                    input_tokens=5,
                    output_tokens=0,
                )
            )
        )
        empty_resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test empty response"},
        )
        self.assertEqual(empty_resp.status_code, 502)
        self.assertEqual(empty_resp.json()["detail"]["code"], "LLM_EMPTY_RESPONSE")

        self._override_with_gemini_mock(
            AsyncMock(return_value=make_mock_gemini_response(raise_on_text=True))
        )
        blocked_resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Test blocked response"},
        )
        self.assertEqual(blocked_resp.status_code, 502)
        self.assertEqual(blocked_resp.json()["detail"]["code"], "LLM_EMPTY_RESPONSE")

    async def test_endpoint_restricted_in_non_dev_environment(self) -> None:
        from app.core.config import get_settings

        prod_settings = Settings(ENVIRONMENT="production")
        app.dependency_overrides[get_settings] = lambda: prod_settings

        resp = await self.client.post(
            "/api/v1/llm/generate",
            json={"prompt": "Should be blocked in production"},
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json()["detail"]["code"], "LLM_DEV_ONLY")

    async def test_existing_system_endpoints_remain_functional(self) -> None:
        root_resp = await self.client.get("/")
        self.assertEqual(root_resp.status_code, 200)
        self.assertEqual(root_resp.json()["name"], "FlowPilot AI API")

        health_resp = await self.client.get("/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.json()["status"], "ok")
