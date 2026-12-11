from app.ai.workflow_planner.dag_builder import DAGBuilder, WorkflowDAGError
from app.schemas.workflow import DecomposedTask

_READER_ACTIONS: frozenset[tuple[str, str]] = frozenset(
    {
        ("google_sheets", "read_rows"),
        ("google_sheets", "get_columns"),
        ("csv_processor", "read_csv"),
        ("csv_processor", "parse_csv"),
        ("csv_processor", "extract_rows"),
        ("excel_processor", "read_excel"),
        ("excel_processor", "parse_excel"),
        ("excel_processor", "extract_rows"),
        ("google_drive", "read_file"),
        ("google_drive", "list_files"),
    }
)

_VALIDATION_ACTIONS: frozenset[str] = frozenset(
    {
        "validate_records",
        "validate_orders",
        "validate_schema",
        "validate_columns",
        "identify_missing_values",
        "validate_email_format",
    }
)

_COMMUNICATION_ACTIONS: frozenset[tuple[str, str]] = frozenset(
    {
        ("gmail", "draft_email"),
        ("gmail", "send_email"),
        ("gmail", "send_confirmation"),
        ("slack", "send_message"),
        ("slack", "notify_channel"),
        ("slack", "send_notification"),
        ("slack", "post_alert"),
    }
)


class DependencyResolver:
    """Deterministically resolves explicit, data, business-rule, and approval dependencies."""

    @staticmethod
    def resolve(tasks: list[DecomposedTask]) -> dict[str, list[str]]:
        """Merge explicit and mandatory business dependencies without allowing LLM overrides."""
        step_ids = [t.step_id for t in tasks]
        step_set = set(step_ids)
        deps: dict[str, list[str]] = {t.step_id: [] for t in tasks}

        def add_dep(step_id: str, prereq_id: str) -> None:
            if prereq_id == step_id or prereq_id not in step_set:
                return
            if prereq_id not in deps[step_id]:
                deps[step_id].append(prereq_id)

        # 1. Explicit dependencies (preserve user/model edges first, validating existence)
        for task in tasks:
            for exp_id in task.explicit_depends_on:
                if exp_id == task.step_id:
                    raise WorkflowDAGError(f"Step '{task.step_id}' cannot depend on itself.")
                if exp_id not in step_set:
                    raise WorkflowDAGError(
                        f"Step '{task.step_id}' references nonexistent dependency '{exp_id}'."
                    )
                add_dep(task.step_id, exp_id)

        # Classify step roles deterministically
        reader_steps = [t.step_id for t in tasks if (t.tool.value, t.action.value) in _READER_ACTIONS]
        validation_steps = [t.step_id for t in tasks if t.action.value in _VALIDATION_ACTIONS]
        dup_detect_steps = [
            t.step_id
            for t in tasks
            if t.tool.value == "data_validation" and t.action.value == "detect_duplicates"
        ]
        dup_filter_steps = [
            t.step_id
            for t in tasks
            if t.tool.value == "data_validation" and t.action.value == "filter_duplicates"
        ]
        draft_email_steps = [
            t.step_id for t in tasks if t.tool.value == "gmail" and t.action.value == "draft_email"
        ]

        last_reader = reader_steps[-1] if reader_steps else None
        last_validator = validation_steps[-1] if validation_steps else None
        last_dup_detect = dup_detect_steps[-1] if dup_detect_steps else None
        last_dup_filter = dup_filter_steps[-1] if dup_filter_steps else None
        last_data_prep = last_dup_filter or last_dup_detect or last_validator or last_reader

        # 2. Enforce mandatory data & business-rule dependencies
        for idx, task in enumerate(tasks):
            pair = (task.tool.value, task.action.value)
            sid = task.step_id

            # Validation depends on upstream reader when present earlier
            if task.action.value in _VALIDATION_ACTIONS:
                earlier_readers = [r for r in reader_steps if step_ids.index(r) < idx]
                if earlier_readers and not deps[sid]:
                    add_dep(sid, earlier_readers[-1])

            # Duplicate detection depends on upstream validation or reader
            if pair == ("data_validation", "detect_duplicates"):
                earlier_val = [v for v in validation_steps if step_ids.index(v) < idx]
                if earlier_val:
                    add_dep(sid, earlier_val[-1])
                elif not deps[sid]:
                    earlier_readers = [r for r in reader_steps if step_ids.index(r) < idx]
                    if earlier_readers:
                        add_dep(sid, earlier_readers[-1])

            # Duplicate filtering MUST depend on duplicate detection when present earlier
            if pair == ("data_validation", "filter_duplicates"):
                earlier_detect = [d for d in dup_detect_steps if step_ids.index(d) < idx]
                if earlier_detect:
                    add_dep(sid, earlier_detect[-1])
                elif not deps[sid] and last_reader and step_ids.index(last_reader) < idx:
                    add_dep(sid, last_reader)

            # Sending emails / notifications / spreadsheet writes depend on validated/filtered data
            if pair in _COMMUNICATION_ACTIONS or pair in (
                ("google_sheets", "append_rows"),
                ("google_sheets", "update_rows"),
            ):
                if pair in (("gmail", "send_email"), ("gmail", "send_confirmation")):
                    earlier_drafts = [d for d in draft_email_steps if step_ids.index(d) < idx]
                    if earlier_drafts:
                        add_dep(sid, earlier_drafts[-1])
                if not deps[sid] and last_data_prep and step_ids.index(last_data_prep) < idx:
                    add_dep(sid, last_data_prep)

            # Reports & Drive uploads depend on upstream processing / external notification steps
            if task.tool.value == "report_generator" or pair == ("google_drive", "upload_file"):
                if pair == ("google_drive", "upload_file"):
                    earlier_reports = [
                        t.step_id for t in tasks[:idx] if t.tool.value == "report_generator"
                    ]
                    if earlier_reports:
                        add_dep(sid, earlier_reports[-1])
                if not deps[sid] and idx > 0:
                    # Depend on upstream terminal data/reporting producers before this step
                    producers = [
                        t.step_id
                        for t in tasks[:idx]
                        if t.tool.value != "report_generator"
                        and (t.tool.value, t.action.value) not in _READER_ACTIONS
                    ]
                    if producers:
                        for prod in producers[-2:]:
                            add_dep(sid, prod)
                    elif last_reader and step_ids.index(last_reader) < idx:
                        add_dep(sid, last_reader)

            # Conditional branch source step must precede branch target
            if task.condition and task.condition.source_step in step_set:
                add_dep(sid, task.condition.source_step)

        # Verify acyclic DAG structure after resolution
        DAGBuilder.from_dependencies(step_ids, deps)
        return deps
