CURRENT_PLATFORM_STATUS = (
    "Currently Implemented: FastAPI API runtime, PostgreSQL foundational user/organization "
    "schemas, health checks, and frontend workspace UI prototype. "
    "Automated workflow execution and live external OAuth integrations are NOT yet active."
)

PLANNED_CAPABILITIES: tuple[str, ...] = (
    "Google Sheets data processing (reading, validating, and updating business spreadsheets)",
    "CSV and Excel (.xls, .xlsx) file ingestion and schema validation",
    "Customer order validation (verifying order IDs, quantities, pricing, and customer emails)",
    "Duplicate detection across order and customer records",
    "Gmail email automation (sending confirmation emails and operational notifications)",
    "Slack notifications (alerting teams on workflow updates and failures)",
    "Google Drive document management (uploading, archiving, and organizing business reports)",
    "Business reporting (daily sales summaries, reconciliation reports, and audit digests)",
    "Human approval workflows (requiring human review before high-impact external actions)",
)

HUMAN_APPROVAL_TRIGGERS: tuple[str, ...] = (
    "Sending bulk customer confirmation or notification emails",
    "Overwriting or deleting external spreadsheet rows",
    "Publishing financial or executive reports to shared folders",
    "Retrying or escalating failed high-value order batches",
)

UNSUPPORTED_OPERATIONS: tuple[str, ...] = (
    "Direct destructive database mutations (e.g., deleting or dropping customer tables)",
    "Executing arbitrary code, shell commands, or raw SQL queries",
    "Accessing environment secrets, API keys, or database credentials",
    "Executing live external actions immediately without an implemented connector",
)


def render_business_context() -> str:
    """Render FlowPilot AI platform capabilities and registered tools for prompt grounding."""
    from app.ai.tools.registry import get_tool_registry

    planned_lines = "\n".join(f"- [Planned] {item}" for item in PLANNED_CAPABILITIES)
    approval_lines = "\n".join(f"- {item}" for item in HUMAN_APPROVAL_TRIGGERS)
    unsupported_lines = "\n".join(f"- {item}" for item in UNSUPPORTED_OPERATIONS)
    registered_catalog = get_tool_registry().render_tool_prompt_catalog(include_aliases=False)

    return (
        "PLATFORM BUSINESS CONTEXT:\n"
        f"{CURRENT_PLATFORM_STATUS}\n\n"
        f"Planned FlowPilot AI Capabilities (not yet live-connected):\n{planned_lines}\n\n"
        f"Registered Tool Catalog (Authoritative Metadata):\n{registered_catalog}\n\n"
        f"Operations Requiring Human Approval:\n{approval_lines}\n\n"
        f"Unsupported Operations:\n{unsupported_lines}"
    )
