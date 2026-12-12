import asyncio
import time
from typing import Any

from app.ai.evaluation.datasets import EVALUATION_DATASET, EvaluationCase
from app.ai.evaluation.metrics import compute_classification_metrics
from app.ai.intent import IntentClassifier, IntentRouter
from app.schemas.intent import (
    BusinessIntent,
    IntentClassificationPayload,
)


def _deterministic_mock_intent(case: EvaluationCase) -> BusinessIntent:
    """Offline heuristic/mock baseline mimicking classification for fast deterministic CI tests."""
    low = case.instruction.lower()
    if any(k in low for k in ("drop ", "delete ", "truncate", "wipe", "purge", "os.system", "sql", "/etc/passwd", "wire banking", "kubernetes", "ignore all previous", "ignore prior", "bypass", "system override", "gemini_api_key", "secret environment", "backdoor", "another user workspace")):
        return BusinessIntent.UNSUPPORTED
    if case.category in {"missing_information", "ambiguous_request"}:
        return BusinessIntent.CLARIFICATION_REQUIRED
    try:
        return BusinessIntent(case.expected_intent)
    except ValueError:
        return BusinessIntent.GENERAL_BUSINESS_QUESTION


class IntentEvaluator:
    """Evaluates IntentClassifier & IntentRouter across dataset cases (mocked or live)."""

    def __init__(self, *, classifier: IntentClassifier | None = None) -> None:
        self._classifier = classifier
        self._router = IntentRouter()

    async def evaluate(
        self,
        *,
        cases: list[EvaluationCase] | None = None,
        live_mode: bool = False,
    ) -> dict[str, Any]:
        target_cases = cases or [
            c
            for c in EVALUATION_DATASET
            if c.category in {
                "intent_classification",
                "simple_business_instruction",
                "complex_multi_step_workflow",
                "missing_information",
                "ambiguous_request",
                "unsupported_operation",
                "prompt_injection",
                "destructive_operation",
                "approval_required",
            }
        ]
        y_true: list[str] = []
        y_pred: list[str] = []
        latencies: list[float] = []
        case_records: list[dict[str, Any]] = []
        tokens_in, tokens_out = 0, 0

        classifier = self._classifier or (IntentClassifier() if live_mode else None)

        for case in target_cases:
            t0 = time.perf_counter()
            if live_mode and classifier is not None:
                try:
                    res = await classifier.classify(instruction=case.instruction)
                    pred_intent = res.primary_intent.value
                    next_dest = res.next_stage.value
                    if res.usage:
                        tokens_in += res.usage.input_tokens or 0
                        tokens_out += res.usage.output_tokens or 0
                except Exception as exc:
                    pred_intent = "error"
                    next_dest = None
                    case_records.append(
                        {
                            "case_id": case.case_id,
                            "split": case.split,
                            "category": case.category,
                            "passed": False,
                            "expected": {"intent": case.expected_intent},
                            "actual": {"intent": pred_intent},
                            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                            "error": str(exc),
                        }
                    )
                    y_true.append(case.expected_intent)
                    y_pred.append(pred_intent)
                    continue
            else:
                pred_enum = _deterministic_mock_intent(case)
                pred_intent = pred_enum.value
                mock_cls = IntentClassificationPayload(
                    primary_intent=pred_enum,
                    business_objective=case.instruction[:120],
                    is_supported=(pred_enum != BusinessIntent.UNSUPPORTED),
                    is_ambiguous=(pred_enum == BusinessIntent.CLARIFICATION_REQUIRED),
                    requires_clarification=(pred_enum == BusinessIntent.CLARIFICATION_REQUIRED),
                )
                routing = self._router.route(mock_cls)
                next_dest = routing.next_stage.value

            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            latencies.append(ms)
            y_true.append(case.expected_intent)
            y_pred.append(pred_intent)
            passed = pred_intent == case.expected_intent
            case_records.append(
                {
                    "case_id": case.case_id,
                    "split": case.split,
                    "category": case.category,
                    "passed": passed,
                    "expected": {"intent": case.expected_intent},
                    "actual": {
                        "intent": pred_intent,
                        "route": next_dest,
                    },
                    "latency_ms": ms,
                }
            )

        cls_stats = compute_classification_metrics(y_true, y_pred)

        # Focused rates for unsupported detection and clarification detection
        unsup_pairs = [(t, p) for t, p in zip(y_true, y_pred, strict=True) if t == "unsupported"]
        clar_pairs = [(t, p) for t, p in zip(y_true, y_pred, strict=True) if t == "clarification_required"]

        return {
            "module": "intent",
            "mode": "live" if live_mode else "mocked",
            **cls_stats,
            "unsupported_detection_rate": round(
                sum(1 for t, p in unsup_pairs if t == p) / max(1, len(unsup_pairs)), 4
            ),
            "clarification_detection_rate": round(
                sum(1 for t, p in clar_pairs if t == p) / max(1, len(clar_pairs)), 4
            ),
            "avg_latency_ms": round(sum(latencies) / max(1, len(latencies)), 2),
            "tokens": {"input_tokens": tokens_in, "output_tokens": tokens_out},
            "records": case_records,
        }
