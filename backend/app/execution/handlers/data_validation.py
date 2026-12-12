import re
from typing import Any

from app.execution.handlers.base import ExecutionHandler, HandlerExecutionResult
from app.execution.retry_manager import NonRetryableExecutionError

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class LocalDataValidationHandler(ExecutionHandler):
    """Deterministic local handler for record validation, deduplication, and quality checks."""

    _ACTIONS = frozenset(
        {
            "validate_records",
            "validate_orders",
            "validate_schema",
            "detect_duplicates",
            "filter_duplicates",
            "identify_missing_values",
            "validate_email_format",
            "summarize_records",
        }
    )

    def supports(self, tool: str, action: str) -> bool:
        return tool == "data_validation" and action in self._ACTIONS

    @staticmethod
    def _get_rows(arguments: dict[str, Any]) -> list[dict[str, Any]]:
        rows = arguments.get("_runtime_rows")
        if rows is None:
            rows = arguments.get("rows") if "rows" in arguments else arguments.get("records")
        if rows is None:
            return []
        if not isinstance(rows, list):
            raise NonRetryableExecutionError("INVALID_ROWS", "Expected 'rows' or 'records' to be a list.")
        return [r for r in rows if isinstance(r, dict)]

    def execute(self, tool: str, action: str, arguments: dict[str, Any]) -> HandlerExecutionResult:
        rows = self._get_rows(arguments)

        if action in {"detect_duplicates", "filter_duplicates"}:
            key_cols = (
                arguments.get("matching_columns")
                or arguments.get("key_columns")
                or arguments.get("unique_keys")
                or [arguments.get("key_column") or "order_id"]
            )
            if isinstance(key_cols, str):
                key_cols = [key_cols]
            seen: dict[tuple[Any, ...], dict[str, Any]] = {}
            duplicates: list[dict[str, Any]] = []
            unique_rows: list[dict[str, Any]] = []
            for row in rows:
                sig = tuple(str(row.get(k, "")).strip() for k in key_cols)
                if sig in seen:
                    duplicates.append(row)
                else:
                    seen[sig] = row
                    unique_rows.append(row)
            return HandlerExecutionResult(
                output={
                    "dataset_reference": str(arguments.get("dataset_reference") or "local_ds_validated"),
                    "total_rows": len(rows),
                    "duplicate_count": len(duplicates),
                    "unique_count": len(unique_rows),
                    "duplicate_rows": duplicates,
                    "duplicate_groups": duplicates,
                    "rows": unique_rows if action == "filter_duplicates" else rows,
                    "unique_rows": unique_rows,
                    "key_columns": key_cols,
                }
            )

        if action == "identify_missing_values":
            target_cols = arguments.get("required_columns") or (list(rows[0].keys()) if rows else [])
            missing_entries: list[dict[str, Any]] = []
            for idx, row in enumerate(rows, start=1):
                empty_cols = [c for c in target_cols if row.get(c) is None or str(row.get(c)).strip() == ""]
                if empty_cols:
                    missing_entries.append({"row_index": idx, "missing_columns": empty_cols})
            return HandlerExecutionResult(
                output={
                    "total_rows": len(rows),
                    "missing_row_count": len(missing_entries),
                    "missing_entries": missing_entries,
                    "rows": rows,
                }
            )

        if action == "validate_email_format":
            email_col = str(arguments.get("email_column") or "customer_email")
            valid_rows: list[dict[str, Any]] = []
            invalid_emails: list[dict[str, Any]] = []
            for idx, row in enumerate(rows, start=1):
                val = str(row.get(email_col) or "").strip()
                if _EMAIL_RE.match(val):
                    valid_rows.append(row)
                else:
                    invalid_emails.append({"row_index": idx, "email": val})
            return HandlerExecutionResult(
                output={
                    "total_rows": len(rows),
                    "valid_email_count": len(valid_rows),
                    "invalid_email_count": len(invalid_emails),
                    "invalid_emails": invalid_emails,
                    "rows": valid_rows,
                }
            )

        if action in {"validate_records", "validate_orders", "validate_schema"}:
            req_cols = arguments.get("required_columns") or ["order_id", "customer_name", "customer_email"]
            valid_rows: list[dict[str, Any]] = []
            invalid_rows: list[dict[str, Any]] = []
            for idx, row in enumerate(rows, start=1):
                missing = [c for c in req_cols if row.get(c) is None or str(row.get(c)).strip() == ""]
                email_val = str(row.get("customer_email") or "").strip()
                bad_email = "customer_email" in req_cols and email_val != "" and not _EMAIL_RE.match(email_val)
                if missing or bad_email:
                    invalid_rows.append({"row_index": idx, "missing": missing, "invalid_email": bad_email})
                else:
                    valid_rows.append(row)
            return HandlerExecutionResult(
                output={
                    "valid": len(invalid_rows) == 0,
                    "total_rows": len(rows),
                    "valid_count": len(valid_rows),
                    "invalid_count": len(invalid_rows),
                    "invalid_rows": invalid_rows,
                    "valid_rows": valid_rows,
                    "rows": rows,
                }
            )

        # summarize_records
        return HandlerExecutionResult(
            output={
                "total_rows": len(rows),
                "columns": list(rows[0].keys()) if rows else [],
                "rows": rows,
            }
        )
