import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx2

from app.ai.config import LLMConfig
from app.ai.gemini_client import GeminiLLMClient
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.prompts import PromptBuilder
from app.ai.tools import (
    ActionSchemaSpec,
    ParameterFieldDefinition,
    ParameterType,
    ToolActionDefinition,
    ToolActionNotFoundError,
    ToolCategory,
    ToolDefinition,
    ToolDiscovery,
    ToolImplementationStatus,
    ToolNotFoundError,
    ToolRegistry,
    ToolRegistryError,
    ToolRiskLevel,
    ToolValidator,
    get_tool_registry,
)
from app.core.config import Settings
from app.main import app
from app.schemas.intent import BusinessIntent


def make_sdk_response(text: str, input_tokens: int = 260, output_tokens: int = 120) -> MagicMock:
    resp = MagicMock()
    resp.text = text
    resp.usage_metadata = SimpleNamespace(
        prompt_token_count=input_tokens,
        candidates_token_count=output_tokens,
        total_token_count=input_tokens + output_tokens,
    )
    return resp


def _sample_tool(tool_id: str = "custom_tool", status: ToolImplementationStatus = ToolImplementationStatus.IMPLEMENTED) -> ToolDefinition:
    return ToolDefinition(
        tool_id=tool_id,
        tool_name="Custom Tool",
        description="Test custom tool definition.",
        category=ToolCategory.DATA_PROCESSING,
        implementation_status=status,
        supported_actions=[
            ToolActionDefinition(
                action_id="ping",
                description="Ping action.",
                input_schema=ActionSchemaSpec(description="No inputs.", fields=[]),
                output_schema=ActionSchemaSpec(description="Pong output.", fields=[]),
                required_permissions=["custom:read"],
                risk_level=ToolRiskLevel.LOW,
                requires_approval=False,
                modifies_external_data=False,
                supports_retry=True,
                is_idempotent=True,
            )
        ],
    )


class TestCustomToolRegistry(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        app.dependency_overrides.clear()
        get_llm_service.cache_clear()
        self.registry = get_tool_registry()
        self.discovery = ToolDiscovery(registry=self.registry)
        self.validator = ToolValidator(registry=self.registry)
        self.client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app),
            base_url="http://testserver",
        )

    async def asyncTearDown(self) -> None:
        app.dependency_overrides.clear()
        get_llm_service.cache_clear()
        await self.client.aclose()

    def _override_llm(self, response_text: str) -> AsyncMock:
        cfg = LLMConfig(
            provider="gemini",
            api_key="fake-test-key",
            model="gemini-2.5-flash",
            temperature=0.2,
            max_output_tokens=1024,
            timeout_seconds=10.0,
        )
        gemini_client = GeminiLLMClient(cfg)
        mock_generate = AsyncMock(return_value=make_sdk_response(response_text))
        fake_sdk = MagicMock()
        fake_sdk.aio.models.generate_content = mock_generate
        gemini_client._client = fake_sdk
        service = LLMService(config=cfg, provider=gemini_client)
        app.dependency_overrides[get_llm_service] = lambda: service
        return mock_generate

    # 1. Registration, Duplicate Rejection, and Runtime Freeze
    def test_01_tool_registration_duplicate_and_freeze(self) -> None:
        custom = ToolRegistry(load_builtin=False, freeze_builtin=False)
        custom.register_tool(_sample_tool("alpha_tool"))
        self.assertEqual(len(custom.list_tools()), 1)

        with self.assertRaises(ToolRegistryError):
            custom.register_tool(_sample_tool("alpha_tool"))

        dup_action_tool = ToolDefinition(
            tool_id="dup_actions",
            tool_name="Dup Actions",
            description="Contains duplicate action identifiers.",
            category=ToolCategory.REPORTING,
            supported_actions=[
                _sample_tool().supported_actions[0],
                _sample_tool().supported_actions[0],
            ],
        )
        with self.assertRaises(ToolRegistryError):
            custom.register_tool(dup_action_tool)

        custom.freeze()
        with self.assertRaises(ToolRegistryError):
            custom.register_tool(_sample_tool("untrusted_runtime_tool"))

        # Built-in singleton registry must be frozen and contain all 8 tools
        self.assertTrue(self.registry.is_frozen)
        self.assertEqual(
            [t.tool_id for t in self.registry.list_tools()],
            [
                "csv_processor",
                "data_validation",
                "excel_processor",
                "gmail",
                "google_drive",
                "google_sheets",
                "report_generator",
                "slack",
            ],
        )

    # 2. Category Filtering, Search, and Action/Schema/Permission Lookup
    def test_02_category_filtering_search_and_action_lookup(self) -> None:
        comm_tools = self.registry.get_tools_by_category(ToolCategory.COMMUNICATION)
        self.assertEqual({t.tool_id for t in comm_tools}, {"gmail", "slack"})

        file_tools = self.registry.get_tools_by_category(ToolCategory.FILE_PROCESSING)
        self.assertEqual({t.tool_id for t in file_tools}, {"csv_processor", "excel_processor"})

        report_tools = self.registry.search_tools("duplicate_report")
        self.assertEqual([t.tool_id for t in report_tools], ["report_generator"])

        sheets = self.registry.get_tool("google_sheets")
        self.assertEqual(sheets.implementation_status, ToolImplementationStatus.PLANNED)
        action = self.registry.get_action("google_sheets", "get_columns")
        self.assertFalse(action.modifies_external_data)
        self.assertEqual(self.registry.get_required_permissions("gmail", "send_email"), ["gmail:send"])

        schemas = self.registry.get_tool_schema("report_generator", "generate_summary")
        self.assertIn("dataset_reference", [f.name for f in schemas["input_schema"].fields])
        self.assertIn("report_reference", [f.name for f in schemas["output_schema"].fields])

        # Destructive file deletion must NOT exist on google_drive
        with self.assertRaises(ToolActionNotFoundError):
            self.registry.get_action("google_drive", "delete_file")

        with self.assertRaises(ToolNotFoundError):
            self.registry.get_tool("unknown_crm")

    # 3. Risk Classification and Backend Approval Enforcement
    def test_03_risk_classification_and_approval_policies(self) -> None:
        read_policy = self.registry.get_approval_policy("google_sheets", "read_rows")
        self.assertEqual(read_policy.risk_level, ToolRiskLevel.LOW)
        self.assertFalse(read_policy.requires_approval)

        dup_policy = self.registry.get_approval_policy("data_validation", "detect_duplicates")
        self.assertEqual(dup_policy.risk_level, ToolRiskLevel.LOW)
        self.assertFalse(dup_policy.requires_approval)

        update_policy = self.registry.get_approval_policy("google_sheets", "update_rows")
        self.assertEqual(update_policy.risk_level, ToolRiskLevel.MEDIUM)
        self.assertTrue(update_policy.requires_approval)

        draft_policy = self.registry.get_approval_policy("gmail", "draft_email")
        self.assertEqual(draft_policy.risk_level, ToolRiskLevel.LOW)
        self.assertFalse(draft_policy.requires_approval)

        send_policy = self.registry.get_approval_policy("gmail", "send_email")
        self.assertEqual(send_policy.risk_level, ToolRiskLevel.HIGH)
        self.assertTrue(send_policy.requires_approval)

        slack_policy = self.registry.get_approval_policy("slack", "notify_channel")
        self.assertTrue(slack_policy.requires_approval)

    # 4. Deterministic Parameter Validation (Executable vs Suggestion & Safety)
    def test_04_parameter_validation_errors_and_modes(self) -> None:
        # Unknown tool & action & unsupported operation
        unk_tool = self.validator.validate(tool_id="unknown_erp", action_id="read")
        self.assertEqual(unk_tool.issues[0].code, "UNKNOWN_TOOL")
        self.assertFalse(unk_tool.is_valid_schema)

        unk_act = self.validator.validate(tool_id="gmail", action_id="delete_inbox")
        self.assertEqual(unk_act.issues[0].code, "UNKNOWN_ACTION")

        unsup = self.validator.validate(tool_id="postgres", action_id="delete_database_records")
        self.assertEqual(unsup.issues[0].code, "UNSUPPORTED_OPERATION")
        self.assertFalse(unsup.is_executable)

        # Missing params: invalid in executable mode, surfaced cleanly in suggestion mode
        missing_exec = self.validator.validate(
            tool_id="gmail",
            action_id="send_email",
            parameters={"recipient": "ops@acme.com"},
            mode="executable",
        )
        self.assertFalse(missing_exec.is_valid_schema)
        self.assertEqual(missing_exec.missing_parameters, ["subject", "body"])
        self.assertIn("MISSING_REQUIRED_PARAMETER", {i.code for i in missing_exec.issues})

        missing_sugg = self.validator.validate(
            tool_id="gmail",
            action_id="send_email",
            parameters={"recipient": "ops@acme.com"},
            mode="suggestion",
        )
        self.assertTrue(missing_sugg.is_valid_schema)
        self.assertFalse(missing_sugg.is_executable)
        self.assertEqual(missing_sugg.missing_parameters, ["subject", "body"])

        # Invalid email, unexpected parameter, invalid parameter type (bool as int)
        bad_types = self.validator.validate(
            tool_id="csv_processor",
            action_id="extract_rows",
            parameters={
                "file_reference": "file_orders_csv",
                "limit": True,
                "unexpected_key": "abc",
            },
        )
        codes = {i.code for i in bad_types.issues}
        self.assertIn("INVALID_PARAMETER_TYPE", codes)
        self.assertIn("UNEXPECTED_PARAMETER", codes)

        bad_email = self.validator.validate(
            tool_id="gmail",
            action_id="draft_email",
            parameters={"recipient": "not-an-email", "subject": "Hi", "body": "Hello"},
        )
        self.assertIn("INVALID_EMAIL_FORMAT", {i.code for i in bad_email.issues})

        # Reject arbitrary filesystem paths & traversal in file_reference
        for dangerous_path in ("/etc/passwd", "../secrets.csv", "C:\\orders.csv", "file:///tmp/a.csv"):
            bad_ref = self.validator.validate(
                tool_id="csv_processor",
                action_id="read_csv",
                parameters={"file_reference": dangerous_path},
            )
            self.assertIn("INVALID_FILE_REFERENCE", {i.code for i in bad_ref.issues})

        # Valid parameters on a PLANNED tool still cannot execute
        planned_valid = self.validator.validate(
            tool_id="csv_processor",
            action_id="read_csv",
            parameters={"file_reference": "file_december_orders_csv"},
            mode="executable",
        )
        self.assertTrue(planned_valid.is_valid_schema)
        self.assertFalse(planned_valid.is_executable)
        self.assertFalse(planned_valid.can_execute_now)
        self.assertEqual(planned_valid.implementation_status, ToolImplementationStatus.PLANNED)
        self.assertEqual([i.code for i in planned_valid.issues], ["PLANNED_TOOL_NOT_EXECUTABLE"])

        # Disabled tool cannot execute
        custom_reg = ToolRegistry(load_builtin=False, freeze_builtin=False)
        custom_reg.register_tool(_sample_tool("disabled_tool", ToolImplementationStatus.DISABLED))
        custom_val = ToolValidator(registry=custom_reg)
        disabled_res = custom_val.validate(tool_id="disabled_tool", action_id="ping")
        self.assertFalse(disabled_res.is_executable)
        self.assertEqual([i.code for i in disabled_res.issues], ["TOOL_DISABLED"])

    # 5. Tool Discovery Service
    def test_05_tool_discovery_mapping(self) -> None:
        email_candidates = self.discovery.discover(primary_intent=BusinessIntent.EMAIL_AUTOMATION)
        self.assertEqual([c.tool_id for c in email_candidates], ["gmail"])
        self.assertEqual(email_candidates[0].actions, ["draft_email", "send_email"])

        report_candidates = self.discovery.discover(
            primary_intent=BusinessIntent.MULTI_STEP_WORKFLOW,
            secondary_intents=[BusinessIntent.FILE_PROCESSING, BusinessIntent.REPORT_GENERATION],
        )
        tool_ids = {c.tool_id for c in report_candidates}
        self.assertIn("csv_processor", tool_ids)
        self.assertIn("excel_processor", tool_ids)
        self.assertIn("report_generator", tool_ids)

        unsupported_candidates = self.discovery.discover(primary_intent=BusinessIntent.UNSUPPORTED)
        self.assertEqual(unsupported_candidates, [])

    # 6. Integration with PromptBuilder, Intent Classification, and Structured Output
    async def test_06_integration_with_prompt_intent_and_structured_output(self) -> None:
        # PromptBuilder dynamically pulls registered tools including report_generator
        built = PromptBuilder().build(
            user_instruction="Generate a duplicate report",
            prompt_version="structured_workflow_v1",
        )
        self.assertIn("report_generator", built.system_instruction)
        self.assertIn("report_generator", built.user_prompt)

        # Intent endpoint populates candidate_tools using ToolRegistry/ToolDiscovery
        intent_json = {
            "primary_intent": "multi_step_workflow",
            "secondary_intents": ["data_retrieval", "email_automation"],
            "business_objective": "Read orders and send confirmation emails",
            "requested_actions": [
                {"action": "read_rows", "target": "Google Sheets", "requires_approval": False},
                {"action": "send_email", "target": "customers", "requires_approval": True},
            ],
            "required_integrations": ["google_sheets", "gmail"],
            "data_sources": ["Google Sheets"],
            "entities": [{"type": "data_source", "value": "Google Sheets", "explicitly_provided": True, "verified": False}],
            "missing_information": [{"field_name": "spreadsheet_id", "question": "Which sheet?", "reason": "Missing"}],
            "clarification_questions": ["Which sheet?"],
            "is_ambiguous": False,
            "requires_clarification": True,
            "requires_approval": True,
            "is_supported": True,
            "unsupported_reason": None,
            "model_confidence_estimate": 0.95,
        }
        self._override_llm(json.dumps(intent_json))
        intent_resp = await self.client.post(
            "/api/v1/ai/intent",
            json={"instruction": "Read customer orders from Google Sheets and send confirmation emails."},
        )
        self.assertEqual(intent_resp.status_code, 200)
        cand_ids = {t["tool_id"] for t in intent_resp.json()["candidate_tools"]}
        self.assertTrue({"google_sheets", "gmail"}.issubset(cand_ids))
        self.assertNotIn("slack", cand_ids)
        self.assertNotIn("csv_processor", cand_ids)

        # Structured output validates newly added report_generator tool via ToolRegistry
        wf_json = {
            "schema_version": "1.0",
            "workflow_name": "Monthly Duplicate Report",
            "workflow_description": "Generate duplicate detection report from uploaded dataset.",
            "intent": "report_generation",
            "planning_status": "planned",
            "steps": [
                {
                    "step_id": 1,
                    "tool": "report_generator",
                    "action": "generate_duplicate_report",
                    "description": "Compile duplicate detection report.",
                    "parameters": {"dataset_reference": "ds_orders_2026", "report_name": "Q4 Duplicates"},
                    "depends_on": [],
                }
            ],
            "required_integrations": [],
            "missing_information": [],
            "approval_requirement": {"required": False, "actions_requiring_approval": []},
        }
        self._override_llm(json.dumps(wf_json))
        struct_resp = await self.client.post(
            "/api/v1/ai/structured",
            json={"instruction": "Generate duplicate report Q4 Duplicates for dataset ds_orders_2026."},
        )
        self.assertEqual(struct_resp.status_code, 200)
        self.assertEqual(struct_resp.json()["workflow"]["steps"][0]["tool"], "report_generator")

    # 7. FastAPI Tool Endpoints & Dev Guard
    async def test_07_fastapi_tools_endpoints_and_dev_guard(self) -> None:
        list_resp = await self.client.get("/api/v1/tools")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(list_resp.json()["total"], 8)
        self.assertFalse(list_resp.json()["execution_available"])

        cat_resp = await self.client.get("/api/v1/tools?category=reporting")
        self.assertEqual(cat_resp.status_code, 200)
        self.assertEqual([t["tool_id"] for t in cat_resp.json()["tools"]], ["report_generator"])

        detail_resp = await self.client.get("/api/v1/tools/gmail")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(detail_resp.json()["tool"]["tool_name"], "Gmail")

        missing_resp = await self.client.get("/api/v1/tools/nonexistent")
        self.assertEqual(missing_resp.status_code, 404)

        actions_resp = await self.client.get("/api/v1/tools/slack/actions?include_aliases=false")
        self.assertEqual(actions_resp.status_code, 200)
        self.assertEqual([a["action_id"] for a in actions_resp.json()["actions"]], ["send_message", "notify_channel"])

        # Discover with mocked LLM
        mock_intent_payload = {
            "primary_intent": "multi_step_workflow",
            "secondary_intents": ["data_retrieval", "email_automation"],
            "business_objective": "Read orders and send confirmation emails",
            "requested_actions": [{"action": "read_rows", "target": "orders", "requires_approval": False}],
            "required_integrations": ["google_sheets", "gmail"],
            "data_sources": ["Google Sheets"],
            "entities": [],
            "missing_information": [{"field_name": "spreadsheet_id", "question": "Which sheet?", "reason": "Missing"}],
            "clarification_questions": ["Which sheet?"],
            "is_ambiguous": False,
            "requires_clarification": True,
            "requires_approval": True,
            "is_supported": True,
            "unsupported_reason": None,
            "model_confidence_estimate": 0.9,
        }
        self._override_llm(json.dumps(mock_intent_payload))
        discover_resp = await self.client.post(
            "/api/v1/tools/discover",
            json={"instruction": "Read customer orders and send confirmation emails."},
        )
        self.assertEqual(discover_resp.status_code, 200)
        d_body = discover_resp.json()
        self.assertFalse(d_body["execution_available"])
        discovered_ids = {t["tool_id"] for t in d_body["candidate_tools"]}
        self.assertTrue({"google_sheets", "gmail"}.issubset(discovered_ids))
        self.assertNotIn("slack", discovered_ids)

        # Validate endpoint (valid suggestion with missing param)
        val_resp = await self.client.post(
            "/api/v1/tools/validate",
            json={
                "tool_id": "google_sheets",
                "action_id": "read_rows",
                "parameters": {},
                "mode": "suggestion",
            },
        )
        self.assertEqual(val_resp.status_code, 200)
        self.assertTrue(val_resp.json()["is_valid_schema"])
        self.assertFalse(val_resp.json()["is_executable"])
        self.assertEqual(val_resp.json()["missing_parameters"], ["spreadsheet_id"])

        # Dev guard on /discover and /validate when ENVIRONMENT=production
        from app.api.routes.llm import ensure_local_development_only

        prod = Settings(ENVIRONMENT="production")
        app.dependency_overrides[ensure_local_development_only] = lambda: ensure_local_development_only(prod)
        guard_resp = await self.client.post(
            "/api/v1/tools/validate",
            json={"tool_id": "gmail", "action_id": "draft_email", "parameters": {}},
        )
        self.assertEqual(guard_resp.status_code, 403)
