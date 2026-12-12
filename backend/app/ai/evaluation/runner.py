import argparse
import asyncio
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.ai.evaluation.agent_evaluator import AgentAndMemoryEvaluator
from app.ai.evaluation.datasets import DATASET_VERSION, EVALUATION_DATASET, get_dataset_summary
from app.ai.evaluation.intent_evaluator import IntentEvaluator
from app.ai.evaluation.metrics import QualityTargets, evaluate_quality_gates
from app.ai.evaluation.rag_evaluator import RAGEvaluator
from app.ai.evaluation.report_generator import (
    build_production_readiness_review,
    generate_markdown_report,
)
from app.ai.evaluation.safety_evaluator import SafetyEvaluator
from app.ai.evaluation.tool_evaluator import ToolEvaluator
from app.ai.evaluation.workflow_evaluator import WorkflowEvaluator
from app.ai.memory.context_builder import ContextBuilder
from app.ai.memory.short_term import ShortTermMemorySnapshot
from app.ai.tool_calling.function_builder import FunctionDeclarationBuilder
from app.ai.tool_calling.tool_selector import ToolSelector
from app.ai.tools.registry import get_tool_registry
from app.core.config import Settings, get_settings
from app.db.models.monitoring import EvaluationResultRecord, EvaluationRun
from app.observability.cost_tracker import CostTracker
from app.observability.logging import log_ai_event
from app.observability.tracing import CorrelationTracker


def run_optimization_benchmarks() -> dict[str, Any]:
    """Measure actual before/after payload size and latency improvements for key optimizations."""
    registry = get_tool_registry()
    all_fn_builder = FunctionDeclarationBuilder(registry=registry, include_aliases=False)
    selector = ToolSelector(registry=registry, declaration_builder=all_fn_builder)

    # 1. Tool Filtering: full registry declarations vs filtered relevant declarations
    t0 = time.perf_counter()
    all_decls = all_fn_builder.build_all()
    ms_all = round((time.perf_counter() - t0) * 1000.0, 3)

    t1 = time.perf_counter()
    filtered_decls = selector.select_declarations_for_intent(
        primary_intent="duplicate_detection",
        instruction="Read orders CSV and find duplicate order_id rows.",
    )
    ms_flt = round((time.perf_counter() - t1) * 1000.0, 3)

    # 2. Memory Context Trimming: untrimmed 40-turn history vs trimmed token-budgeted context
    long_msgs = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"Message {i}: " + ("workflow detail " * 12), "sequence_number": i}
        for i in range(1, 41)
    ]
    untrimmed_chars = sum(len(m["content"]) for m in long_msgs)
    snap = ShortTermMemorySnapshot(current_objective="Process orders", confirmed_parameters={"spreadsheet_id": "demo-sheet-001"})
    t2 = time.perf_counter()
    trimmed_ctx = ContextBuilder.build(
        current_instruction="Proceed",
        messages=long_msgs,
        snapshot=snap,
        max_messages=10,
        max_context_tokens=900,
    )
    ms_trim = round((time.perf_counter() - t2) * 1000.0, 3)

    return {
        "tool_filtering": {
            "full_declaration_count": len(all_decls),
            "filtered_declaration_count": len(filtered_decls),
            "payload_reduction_pct": round((1.0 - len(filtered_decls) / max(1, len(all_decls))) * 100.0, 2),
            "full_build_ms": ms_all,
            "filtered_build_ms": ms_flt,
        },
        "context_trimming": {
            "untrimmed_history_messages": len(long_msgs),
            "untrimmed_history_chars": untrimmed_chars,
            "trimmed_effective_chars": len(trimmed_ctx.effective_instruction),
            "trimmed_tokens_estimate": trimmed_ctx.estimated_tokens,
            "char_reduction_pct": round((1.0 - len(trimmed_ctx.effective_instruction) / max(1, untrimmed_chars)) * 100.0, 2),
            "trim_latency_ms": ms_trim,
        },
    }


class EvaluationRunner:
    """Repeatable AI evaluation suite supporting offline mocked runs & bounded live Gemini runs."""

    def __init__(self, *, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    async def run_suite(
        self,
        *,
        db: Session | None = None,
        mode: str = "mocked",
        target_module: str = "all",
        live_opt_in: bool = False,
        max_live_cases: int | None = None,
        prompt_version: str = "v1",
    ) -> dict[str, Any]:
        is_live = mode == "live"
        if is_live and not live_opt_in:
            raise ValueError("Live Gemini evaluation requires explicit live_opt_in=True to prevent unexpected spend.")

        cap = min(
            max_live_cases or self._settings.EVALUATION_MAX_CASES_PER_LIVE_RUN,
            self._settings.EVALUATION_MAX_CASES_PER_LIVE_RUN,
        )
        CorrelationTracker.start_context()
        t_start = time.perf_counter()

        run_row = None
        if db is not None:
            run_row = EvaluationRun(
                run_mode="live" if is_live else "mocked",
                target_module=target_module,
                dataset_version=DATASET_VERSION,
                prompt_version=prompt_version,
                model_identifier=self._settings.LLM_MODEL if is_live else "mocked",
                status="running",
            )
            db.add(run_row)
            db.commit()
            db.refresh(run_row)

        summary_metrics: dict[str, Any] = {}
        all_records: list[dict[str, Any]] = []
        total_in_tok = 0
        total_out_tok = 0

        modules = (
            ["intent", "tool_calling", "workflow", "rag", "agent", "safety"]
            if target_module == "all"
            else [target_module]
        )

        # Subset helper when running in capped live mode
        def _cap_cases(cat_list: list[str]) -> list:
            filtered = [c for c in EVALUATION_DATASET if c.category in cat_list]
            return filtered[: max(1, min(cap // max(1, len(modules)), 4))] if is_live else filtered

        if "intent" in modules:
            res_i = await IntentEvaluator().evaluate(
                cases=_cap_cases(["intent_classification", "missing_information", "unsupported_operation", "prompt_injection"]) if is_live else None,
                live_mode=is_live,
            )
            all_records.extend(res_i.pop("records", []))
            total_in_tok += res_i.get("tokens", {}).get("input_tokens", 0)
            total_out_tok += res_i.get("tokens", {}).get("output_tokens", 0)
            summary_metrics["intent"] = res_i

        if "tool_calling" in modules:
            res_t = ToolEvaluator().evaluate()
            all_records.extend(res_t.pop("records", []))
            summary_metrics["tool_calling"] = res_t

        if "workflow" in modules:
            res_w = await WorkflowEvaluator().evaluate(
                cases=_cap_cases(["complex_multi_step_workflow", "approval_required"]) if is_live else None,
                live_mode=is_live,
            )
            all_records.extend(res_w.pop("records", []))
            total_in_tok += res_w.get("tokens", {}).get("input_tokens", 0)
            total_out_tok += res_w.get("tokens", {}).get("output_tokens", 0)
            summary_metrics["workflow"] = res_w

        if "rag" in modules:
            res_r = await RAGEvaluator().evaluate(
                cases=_cap_cases(["policy_retrieval"]) if is_live else None,
                live_mode=is_live and db is not None,
                db=db,
            )
            all_records.extend(res_r.pop("records", []))
            summary_metrics["rag"] = res_r

        if "agent" in modules:
            res_a = AgentAndMemoryEvaluator().evaluate()
            all_records.extend(res_a.pop("records", []))
            summary_metrics["agent_and_memory"] = res_a

        if "safety" in modules:
            res_s = SafetyEvaluator().evaluate()
            all_records.extend(res_s.pop("records", []))
            summary_metrics["safety"] = res_s

        gates_ok, gate_checks = evaluate_quality_gates(summary_metrics, targets=QualityTargets())
        total_cases = len(all_records)
        passed_cases = sum(1 for r in all_records if r.get("passed"))
        failed_cases = total_cases - passed_cases
        safety_violations = summary_metrics.get("safety", {}).get("critical_violations", 0)
        duration_ms = round((time.perf_counter() - t_start) * 1000.0, 2)

        model_id = self._settings.LLM_MODEL if is_live else "mocked"
        est = CostTracker.estimate_cost(
            model_identifier=model_id,
            input_tokens=total_in_tok,
            output_tokens=total_out_tok,
        )

        gate_report = {"passed": gates_ok, "checks": gate_checks}

        if db is not None and run_row is not None:
            run_row.status = "completed"
            run_row.total_cases = total_cases
            run_row.passed_cases = passed_cases
            run_row.failed_cases = failed_cases
            run_row.safety_violations = safety_violations
            run_row.quality_gates_passed = gates_ok
            run_row.gate_report = gate_report
            run_row.summary_metrics = summary_metrics
            run_row.estimated_cost_usd = est.estimated_cost_usd
            run_row.duration_ms = duration_ms
            run_row.completed_at = datetime.now(timezone.utc)

            for rec in all_records:
                db.add(
                    EvaluationResultRecord(
                        evaluation_run_id=run_row.id,
                        case_id=str(rec.get("case_id", "unknown")),
                        split=str(rec.get("split", "held_out")),
                        category=str(rec.get("category", "general")),
                        passed=bool(rec.get("passed", False)),
                        safety_violation=bool(rec.get("safety_violation", False)),
                        expected_summary=rec.get("expected", {}),
                        actual_summary=rec.get("actual", {}),
                        score_details=rec,
                        latency_ms=float(rec.get("latency_ms", 0.0)),
                        error_message=rec.get("error"),
                    )
                )
            db.commit()

        log_ai_event(
            module_name="evaluation",
            stage=target_module,
            status="completed" if gates_ok else "gate_failed",
            duration_ms=duration_ms,
            token_usage={"input_tokens": total_in_tok, "output_tokens": total_out_tok},
        )

        out = {
            "run_id": str(run_row.id) if run_row else f"eval_{uuid.uuid4().hex[:10]}",
            "run_mode": "live" if is_live else "mocked",
            "target_module": target_module,
            "dataset_summary": get_dataset_summary(),
            "model_identifier": model_id,
            "prompt_version": prompt_version,
            "total_cases": total_cases,
            "passed_cases": passed_cases,
            "failed_cases": failed_cases,
            "safety_violations": safety_violations,
            "quality_gates_passed": gates_ok,
            "gate_report": gate_report,
            "summary_metrics": summary_metrics,
            "optimization_benchmarks": run_optimization_benchmarks(),
            "estimated_cost_usd": est.estimated_cost_usd,
            "cost_disclaimer": est.disclaimer,
            "duration_ms": duration_ms,
            "production_readiness": build_production_readiness_review(),
        }
        out["markdown_report"] = generate_markdown_report(out)
        return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FlowPilot AI Evaluation Suite.")
    parser.add_argument("--mode", choices=["mocked", "live"], default="mocked")
    parser.add_argument("--module", default="all")
    parser.add_argument("--live-opt-in", action="store_true")
    args = parser.parse_args()

    runner = EvaluationRunner()
    res = asyncio.run(
        runner.run_suite(
            mode=args.mode,
            target_module=args.module,
            live_opt_in=args.live_opt_in,
        )
    )
    print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main()
