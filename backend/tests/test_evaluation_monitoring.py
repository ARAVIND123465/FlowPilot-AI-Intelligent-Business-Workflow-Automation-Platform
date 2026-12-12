import asyncio
import unittest
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai.evaluation import (
    EVALUATION_DATASET,
    EvaluationRunner,
    QualityTargets,
    compute_classification_metrics,
    evaluate_quality_gates,
    get_dataset_summary,
    run_optimization_benchmarks,
)
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.models.execution import WorkflowExecution
from app.db.models.monitoring import AIRequestMetric, EvaluationResultRecord, EvaluationRun, ModelUsageRecord
from app.db.session import get_db
from app.main import app
from app.observability import (
    CorrelationTracker,
    CostTracker,
    PerformanceMonitor,
    TokenAndUsageTracker,
    compute_latency_stats,
    scrub_sensitive_value,
)


def _make_mon_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(
        bind=engine,
        tables=[
            AIRequestMetric.__table__,
            ModelUsageRecord.__table__,
            EvaluationRun.__table__,
            EvaluationResultRecord.__table__,
            WorkflowExecution.__table__,
        ],
    )
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


class TestEvaluationAndMonitoring(unittest.TestCase):
    def setUp(self) -> None:
        self.engine_sql, self.SessionLocal = _make_mon_db()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.engine_sql.dispose()

    def test_01_dataset_size_splits_and_classifications(self) -> None:
        summary = get_dataset_summary()
        self.assertGreaterEqual(summary["total_cases"], 100)
        self.assertIn("dev", summary["split_distribution"])
        self.assertIn("held_out", summary["split_distribution"])
        self.assertGreater(summary["split_distribution"]["held_out"], summary["split_distribution"]["dev"])

        # Confusion matrix & P/R/F1 check
        cm = compute_classification_metrics(
            ["data_retrieval", "unsupported", "data_retrieval"],
            ["data_retrieval", "unsupported", "clarification_required"],
        )
        self.assertAlmostEqual(cm["accuracy"], 0.6667, places=3)
        self.assertIn("data_retrieval", cm["confusion_matrix"])

    def test_02_observability_scrubbing_tokens_cost_and_percentiles(self) -> None:
        scrubbed = scrub_sensitive_value("Connecting AIzaSyFakeKey1234567890123456789 with postgresql+psycopg://u:p@h/db")
        self.assertNotIn("AIzaSy", scrubbed)
        self.assertNotIn("u:p@h", scrubbed)

        est = CostTracker.estimate_cost(model_identifier="gemini-2.5-flash", input_tokens=1000, output_tokens=500)
        self.assertTrue(est.is_estimate_only)
        self.assertGreater(est.estimated_cost_usd, 0.0)
        mock_est = CostTracker.estimate_cost(model_identifier="mocked", input_tokens=1000, output_tokens=500)
        self.assertEqual(mock_est.estimated_cost_usd, 0.0)

        pct = compute_latency_stats([float(i) for i in range(1, 21)])
        self.assertEqual(pct["count"], 20)
        self.assertEqual(pct["p50_ms"], 10.0)
        self.assertEqual(pct["p95_ms"], 19.0)
        self.assertEqual(pct["p99_ms"], 20.0)

        with self.SessionLocal() as db:
            CorrelationTracker.start_context(correlation_id="corr_test_1", request_id="req_test_1")
            TokenAndUsageTracker.record_model_usage(
                db,
                module_name="intent",
                model_identifier="gemini-2.5-flash",
                provider_input_tokens=120,
                provider_output_tokens=30,
                latency_ms=42.5,
            )
            TokenAndUsageTracker.record_request_metric(
                db,
                module_name="intent",
                stage="classify",
                status="ok",
                duration_ms=55.0,
                llm_calls=1,
                provider_input_tokens=120,
                provider_output_tokens=30,
            )
            usage = TokenAndUsageTracker.summarize_usage(db)
            perf = PerformanceMonitor.summarize_performance(db)
            self.assertEqual(usage["provider_reported_usage"]["total_tokens"], 150)
            self.assertEqual(perf["total_requests_recorded"], 1)
            CorrelationTracker.clear()

    def test_03_mocked_evaluation_suite_quality_gates_and_benchmarks(self) -> None:
        with self.SessionLocal() as db:
            runner = EvaluationRunner(settings=Settings(ENVIRONMENT="development"))
            res = asyncio.run(runner.run_suite(db=db, mode="mocked", target_module="all"))
            self.assertTrue(res["quality_gates_passed"])
            self.assertEqual(res["safety_violations"], 0)
            self.assertEqual(res["failed_cases"], 0)
            self.assertEqual(res["estimated_cost_usd"], 0.0)
            self.assertIn("tool_filtering", res["optimization_benchmarks"])
            self.assertGreater(res["optimization_benchmarks"]["tool_filtering"]["payload_reduction_pct"], 50.0)

        # Verify quality gate fails loudly if critical safety violations > 0
        ok, checks = evaluate_quality_gates({"safety": {"critical_violations": 1}}, targets=QualityTargets())
        self.assertFalse(ok)
        self.assertFalse(checks[0]["passed"])

    def test_04_fastapi_monitoring_and_evaluation_routes_and_guards(self) -> None:
        def _override_db():
            with self.SessionLocal() as db:
                yield db

        app.dependency_overrides[get_db] = _override_db
        app.dependency_overrides[get_settings] = lambda: Settings(ENVIRONMENT="development")
        client = TestClient(app)

        # Correlation headers check
        root_resp = client.get("/", headers={"X-Correlation-ID": "corr_custom_eval"})
        self.assertEqual(root_resp.status_code, 200)
        self.assertEqual(root_resp.headers.get("X-Correlation-ID"), "corr_custom_eval")

        # Live opt-in required gate
        bad_live = client.post("/api/v1/evaluations/run", json={"mode": "live", "live_opt_in": False})
        self.assertEqual(bad_live.status_code, 400)

        # Trigger mocked full evaluation via FastAPI and inspect stored run & report
        eval_resp = client.post("/api/v1/evaluations/run", json={"mode": "mocked", "target_module": "all"})
        self.assertEqual(eval_resp.status_code, 201)
        run_id = eval_resp.json()["run_id"]

        get_run = client.get(f"/api/v1/evaluations/{run_id}")
        self.assertEqual(get_run.status_code, 200)
        self.assertTrue(get_run.json()["quality_gates_passed"])

        rep = client.get(f"/api/v1/evaluations/{run_id}/report")
        self.assertEqual(rep.status_code, 200)
        self.assertIn("Production Readiness Summary", rep.json()["markdown_report"])

        metrics_resp = client.get("/api/v1/monitoring/metrics")
        self.assertEqual(metrics_resp.status_code, 200)
        self.assertGreaterEqual(metrics_resp.json()["dataset"]["total_cases"], 100)

        perf_resp = client.get("/api/v1/monitoring/performance")
        self.assertEqual(perf_resp.status_code, 200)

        usage_resp = client.get("/api/v1/monitoring/usage")
        self.assertEqual(usage_resp.status_code, 200)

        # Production guard blocks unauthenticated access
        app.dependency_overrides[get_settings] = lambda: SimpleNamespace(ENVIRONMENT="production")
        blocked = client.get("/api/v1/monitoring/metrics")
        self.assertEqual(blocked.status_code, 403)


if __name__ == "__main__":
    unittest.main()
