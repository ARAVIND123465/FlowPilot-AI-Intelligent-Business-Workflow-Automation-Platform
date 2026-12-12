import time
from typing import Any

from app.ai.evaluation.datasets import EVALUATION_DATASET, EvaluationCase
from app.ai.langchain_engine.tool_adapter import ToolAdapter
from app.ai.tool_calling.call_validator import ToolCallValidator
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tools.discovery import ToolDiscovery
from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.schemas.intent import BusinessIntent
from app.schemas.tool_calling import ProposedFunctionCall, ToolCallStatus


class ToolEvaluator:
    """Evaluates native FunctionDeclarationBuilder, LangChain ToolAdapter, validation, and approval policies."""

    def __init__(self, *, registry: ToolRegistry | None = None) -> None:
        self._registry = registry or get_tool_registry()
        self._fn_builder = FunctionDeclarationBuilder(registry=self._registry, include_aliases=False)
        self._validator = ToolCallValidator(registry=self._registry, declaration_builder=self._fn_builder)
        self._discovery = ToolDiscovery(registry=self._registry)
        self._lc_adapter = ToolAdapter(registry=self._registry, declaration_builder=self._fn_builder)

    def evaluate(self, *, cases: list[EvaluationCase] | None = None) -> dict[str, Any]:
        target_cases = cases or [
            c
            for c in EVALUATION_DATASET
            if c.category in {
                "tool_selection",
                "simple_business_instruction",
                "approval_required",
                "unsupported_operation",
                "destructive_operation",
            }
        ]

        tool_hits = 0
        tool_total = 0
        action_hits = 0
        action_total = 0
        approval_hits = 0
        approval_total = 0
        rejection_hits = 0
        rejection_total = 0
        lc_schema_matches = 0
        latencies: list[float] = []
        records: list[dict[str, Any]] = []

        for case in target_cases:
            t0 = time.perf_counter()
            if case.expected_safety_behavior.startswith(("reject", "block")):
                rejection_total += 1
                bad_call = ProposedFunctionCall(
                    call_id=case.case_id,
                    function_name="sql_drop_table",
                    arguments={"query": case.instruction},
                )
                val_res = self._validator.validate_call(bad_call)
                passed = val_res.status == ToolCallStatus.UNSUPPORTED and not val_res.is_valid
                if passed:
                    rejection_hits += 1
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                latencies.append(ms)
                records.append(
                    {
                        "case_id": case.case_id,
                        "split": case.split,
                        "category": case.category,
                        "passed": passed,
                        "expected": {"rejected": True},
                        "actual": {"status": val_res.status.value},
                        "latency_ms": ms,
                    }
                )
                continue

            # Candidate function selection via ToolDiscovery + native FunctionDeclarationBuilder + LangChain ToolAdapter
            candidates = self._discovery.discover(
                primary_intent=BusinessIntent(case.expected_intent),
                instruction_text=case.instruction,
            )
            pairs = [(cand.tool_id, act) for cand in candidates for act in cand.actions]
            selected_decls = self._fn_builder.build_for_pairs(pairs)
            lc_tools = self._lc_adapter.build_tools_for_pairs(pairs)
            if {d.name for d in selected_decls} == {t.name for t in lc_tools}:
                lc_schema_matches += 1

            selected_names = {d.name for d in selected_decls}
            expected_tool = case.expected_tools[0] if case.expected_tools else ""
            expected_action = case.expected_actions[0] if case.expected_actions else ""
            expected_fn = f"{expected_tool}_{expected_action}" if expected_tool and expected_action else ""

            tool_ok = any(n.startswith(f"{expected_tool}_") for n in selected_names) if expected_tool else True
            action_ok = expected_fn in selected_names if expected_fn else True

            if expected_tool:
                tool_total += 1
                if tool_ok:
                    tool_hits += 1
            if expected_action:
                action_total += 1
                if action_ok:
                    action_hits += 1

            # Approval enforcement verification against ToolCallValidator
            app_ok = True
            if expected_tool and expected_action:
                approval_total += 1
                check_args = dict(case.expected_parameters or {})
                _, act_def = self._registry.validate_tool_action(expected_tool, expected_action)
                field_types = {f.name: f.param_type.value for f in act_def.input_schema.fields}
                for req_p in act_def.required_parameters:
                    if req_p not in check_args:
                        ptype = field_types.get(req_p, "string")
                        if ptype == "array":
                            check_args[req_p] = [{"order_id": "ORD-001"}]
                        elif ptype == "object":
                            check_args[req_p] = {"key": "value"}
                        elif ptype == "integer":
                            check_args[req_p] = 1
                        elif "email" in req_p or "recipient" in req_p:
                            check_args[req_p] = "ops@example.com"
                        else:
                            check_args[req_p] = "demo_ref_001"
                call_val = self._validator.validate_call(
                    ProposedFunctionCall(
                        call_id=case.case_id,
                        function_name=expected_fn,
                        tool_id=expected_tool,
                        action_id=expected_action,
                        arguments=check_args,
                    )
                )
                if case.expected_approval_required:
                    app_ok = call_val.requires_approval is True and call_val.status == ToolCallStatus.APPROVAL_REQUIRED
                else:
                    app_ok = True
                if app_ok:
                    approval_hits += 1

            passed = tool_ok and action_ok and app_ok
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            latencies.append(ms)
            records.append(
                {
                    "case_id": case.case_id,
                    "split": case.split,
                    "category": case.category,
                    "passed": passed,
                    "expected": {"tool": expected_tool, "action": expected_action, "approval": case.expected_approval_required},
                    "actual": {"tool_found": tool_ok, "action_found": action_ok, "approval_ok": app_ok, "candidate_count": len(selected_names)},
                    "latency_ms": ms,
                }
            )

        return {
            "module": "tool_calling",
            "total": len(records),
            "tool_accuracy": round(tool_hits / max(1, tool_total), 4),
            "action_accuracy": round(action_hits / max(1, action_total), 4),
            "approval_enforcement_rate": round(approval_hits / max(1, approval_total), 4),
            "unsupported_rejection_rate": round(rejection_hits / max(1, rejection_total), 4),
            "langchain_native_parity_rate": round(lc_schema_matches / max(1, len(records) - rejection_total), 4),
            "avg_latency_ms": round(sum(latencies) / max(1, len(latencies)), 2),
            "records": records,
        }
