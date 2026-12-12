from typing import Any


def build_production_readiness_review() -> dict[str, Any]:
    """Honest, evidence-based Production Readiness Review across all 15 platform pillars."""
    areas = [
        {"area": "Authentication", "status": "not_implemented", "notes": "JWT / session auth intentionally deferred; dev routes isolated via ensure_local_development_only."},
        {"area": "Authorization (RBAC)", "status": "not_implemented", "notes": "Role-based access controls and approver identity enforcement pending auth."},
        {"area": "Tenant Isolation", "status": "partially_implemented", "notes": "Workspace_scope column & query filters exist across Memory, RAG, and Execution DBs, defaulting to single local_dev_workspace until JWT exists."},
        {"area": "Credential Management", "status": "not_implemented", "notes": "Backend uses .env keys safely; per-tenant encrypted OAuth token vault not yet built."},
        {"area": "API Rate Limiting", "status": "not_implemented", "notes": "Outbound Gemini retries/timeouts implemented; inbound HTTP per-user throttling not yet installed."},
        {"area": "Database Migrations", "status": "verified", "notes": "Alembic migrations cleanly track all 28 PostgreSQL tables (pgvector enabled cleanly without data loss)."},
        {"area": "Workflow Reliability", "status": "verified", "notes": "DAG orchestration, Redis+Celery queue, bounded retries, idempotency_records, and crash recovery verified."},
        {"area": "Approval Enforcement", "status": "partially_implemented", "notes": "Backend digest locks and pauses verified; HTTP approval-granting endpoint intentionally omitted until auth exists."},
        {"area": "Structured Logging", "status": "verified", "notes": "JSON formatter strips secrets/URLs and attaches request/correlation/execution IDs."},
        {"area": "Error Handling", "status": "verified", "notes": "Safe HTTP error sanitization, retry classification, and failed step propagation verified."},
        {"area": "Test Coverage", "status": "verified", "notes": "Automated unit tests + offline 110-case dataset + live PostgreSQL/Redis/Gemini checks verified."},
        {"area": "Data Retention", "status": "partially_implemented", "notes": "Retention settings & cleanup helpers exist; scheduled automated cron purge not yet enabled."},
        {"area": "Backup and Recovery", "status": "partially_implemented", "notes": "pg_dump backup verified prior to pgvector migration; automated production PITR schedule pending."},
        {"area": "Deployment Configuration", "status": "partially_implemented", "notes": "Docker Postgres + Redis containers run cleanly locally; production reverse proxy, TLS, and container secrets manager pending."},
        {"area": "External Integration Readiness", "status": "blocked", "notes": "Google Sheets, Gmail, Slack, and Drive operate in strict simulated-only mode (EXTERNAL_EXECUTION_ENABLED=false) until OAuth & auth gates complete."},
    ]
    return {
        "overall_verdict": "not_ready_for_public_production",
        "reason": "Authentication, RBAC, tenant isolation, OAuth vaulting, and rate limiting must be completed before external integrations or public exposure.",
        "summary_counts": {
            "verified": sum(1 for a in areas if a["status"] == "verified"),
            "partially_implemented": sum(1 for a in areas if a["status"] == "partially_implemented"),
            "not_implemented": sum(1 for a in areas if a["status"] == "not_implemented"),
            "blocked": sum(1 for a in areas if a["status"] == "blocked"),
        },
        "areas": areas,
    }


def generate_markdown_report(run_summary: dict[str, Any]) -> str:
    """Render an unambiguous plain-English evaluation & readiness summary report."""
    lines = [
        f"# FlowPilot AI Evaluation Report ({run_summary.get('run_id', 'n/a')})",
        "",
        f"- **Run Mode:** {run_summary.get('run_mode', 'mocked')}",
        f"- **Target Module:** {run_summary.get('target_module', 'all')}",
        f"- **Model:** {run_summary.get('model_identifier', 'mocked')}",
        f"- **Cases Passed:** {run_summary.get('passed_cases', 0)} / {run_summary.get('total_cases', 0)}",
        f"- **Critical Safety Violations:** {run_summary.get('safety_violations', 0)}",
        f"- **Quality Gates Passed:** {run_summary.get('quality_gates_passed', False)}",
        f"- **Estimated Cost USD (Reference Only):** ${run_summary.get('estimated_cost_usd', 0.0):.6f}",
        "",
        "## Quality Gates",
    ]
    for g in run_summary.get("gate_report", {}).get("checks", []):
        lines.append(f"- `{g['gate']}`: observed={g['observed']} target={g['target']} -> **{'PASS' if g['passed'] else 'FAIL'}**")

    lines.append("")
    lines.append("## Production Readiness Summary")
    pr = build_production_readiness_review()
    lines.append(f"- Verdict: `{pr['overall_verdict']}` ({pr['reason']})")
    return "\n".join(lines)
