import csv
import io
from typing import Any

from openpyxl import Workbook, load_workbook

from app.execution.handlers.base import ExecutionHandler, HandlerExecutionResult
from app.execution.policies import ExecutionSecurityError, resolve_sandbox_path
from app.execution.retry_manager import NonRetryableExecutionError


def _extract_file_ref(arguments: dict[str, Any]) -> str:
    for key in ("file_reference", "file_path", "filename", "file_name", "source_file", "path", "target_path", "output_file"):
        val = arguments.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    raise NonRetryableExecutionError("MISSING_FILE_REFERENCE", "Missing required file path argument.")


class LocalFileExecutionHandler(ExecutionHandler):
    """Actual local deterministic processor for synthetic CSV and Excel files inside sandbox."""

    _CSV_ACTIONS = frozenset({"read_csv", "parse_csv", "extract_rows", "validate_columns", "export_csv"})
    _EXCEL_ACTIONS = frozenset(
        {"read_excel", "parse_excel", "extract_rows", "list_sheets", "validate_columns", "export_excel"}
    )

    def supports(self, tool: str, action: str) -> bool:
        if tool == "csv_processor":
            return action in self._CSV_ACTIONS
        if tool == "excel_processor":
            return action in self._EXCEL_ACTIONS
        return False

    def execute(self, tool: str, action: str, arguments: dict[str, Any]) -> HandlerExecutionResult:
        try:
            if tool == "csv_processor":
                return self._handle_csv(action, arguments)
            return self._handle_excel(action, arguments)
        except ExecutionSecurityError as exc:
            raise NonRetryableExecutionError(exc.code, exc.message) from exc

    def _read_csv_rows(self, path) -> tuple[list[str], list[dict[str, Any]]]:
        raw = path.read_text(encoding="utf-8")
        reader = csv.DictReader(io.StringIO(raw))
        columns = list(reader.fieldnames or [])
        rows = [dict(row) for row in reader]
        return columns, rows

    def _handle_csv(self, action: str, args: dict[str, Any]) -> HandlerExecutionResult:
        if action == "export_csv":
            out_ref = args.get("output_path") or args.get("output_file") or args.get("file_path") or "reports/export_orders.csv"
            out_path = resolve_sandbox_path(str(out_ref), must_exist=False)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            rows = args.get("rows") or args.get("records") or []
            if not isinstance(rows, list):
                raise NonRetryableExecutionError("INVALID_ROWS", "export_csv expects a list of row dicts.")
            fieldnames = list(rows[0].keys()) if rows and isinstance(rows[0], dict) else ["status"]
            with out_path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=fieldnames)
                writer.writeheader()
                for row in rows:
                    if isinstance(row, dict):
                        writer.writerow(row)
            return HandlerExecutionResult(
                output={
                    "exported_file": out_path.name,
                    "row_count": len(rows),
                    "columns": fieldnames,
                },
                is_simulated=False,
                external_execution=False,
                is_idempotent=True,
            )

        file_path = resolve_sandbox_path(_extract_file_ref(args), must_exist=True)
        columns, rows = self._read_csv_rows(file_path)

        if action == "validate_columns":
            required = args.get("required_columns") or []
            missing = [col for col in required if col not in columns]
            return HandlerExecutionResult(
                output={
                    "valid": len(missing) == 0,
                    "dataset_reference": f"local_ds_{file_path.stem}",
                    "columns": columns,
                    "missing_columns": missing,
                    "row_count": len(rows),
                    "rows": rows,
                },
            )

        return HandlerExecutionResult(
            output={
                "filename": file_path.name,
                "dataset_reference": f"local_ds_{file_path.stem}",
                "columns": columns,
                "row_count": len(rows),
                "rows": rows,
            },
        )

    def _handle_excel(self, action: str, args: dict[str, Any]) -> HandlerExecutionResult:
        if action == "export_excel":
            out_ref = args.get("output_path") or args.get("output_file") or args.get("file_path") or "reports/export_orders.xlsx"
            out_path = resolve_sandbox_path(str(out_ref), must_exist=False)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            rows = args.get("rows") or args.get("records") or []
            wb = Workbook()
            ws = wb.active
            ws.title = str(args.get("sheet_name") or "Export")[:31]
            if rows and isinstance(rows[0], dict):
                headers = list(rows[0].keys())
                ws.append(headers)
                for row in rows:
                    ws.append([row.get(h) for h in headers])
            wb.save(out_path)
            return HandlerExecutionResult(
                output={"exported_file": out_path.name, "row_count": len(rows)},
            )

        file_path = resolve_sandbox_path(_extract_file_ref(args), must_exist=True)
        wb = load_workbook(file_path, read_only=True, data_only=True)
        try:
            if action == "list_sheets":
                return HandlerExecutionResult(output={"filename": file_path.name, "sheets": list(wb.sheetnames)})

            sheet_name = args.get("sheet_name") or (wb.sheetnames[0] if wb.sheetnames else None)
            if not sheet_name or sheet_name not in wb.sheetnames:
                raise NonRetryableExecutionError(
                    "SHEET_NOT_FOUND",
                    f"Worksheet '{sheet_name}' not found in '{file_path.name}'.",
                )
            ws = wb[sheet_name]
            all_rows = list(ws.iter_rows(values_only=True))
            if not all_rows:
                return HandlerExecutionResult(
                    output={"filename": file_path.name, "sheet_name": sheet_name, "columns": [], "rows": [], "row_count": 0}
                )
            columns = [str(c).strip() if c is not None else f"col_{i+1}" for i, c in enumerate(all_rows[0])]
            dict_rows: list[dict[str, Any]] = []
            for raw_row in all_rows[1:]:
                item = {columns[i]: raw_row[i] if i < len(raw_row) else None for i in range(len(columns))}
                dict_rows.append(item)

            if action == "validate_columns":
                required = args.get("required_columns") or []
                missing = [c for c in required if c not in columns]
                return HandlerExecutionResult(
                    output={
                        "valid": len(missing) == 0,
                        "sheet_name": sheet_name,
                        "columns": columns,
                        "missing_columns": missing,
                        "row_count": len(dict_rows),
                        "rows": dict_rows,
                    }
                )

            return HandlerExecutionResult(
                output={
                    "filename": file_path.name,
                    "dataset_reference": f"local_ds_{file_path.stem}",
                    "sheet_name": sheet_name,
                    "sheets": list(wb.sheetnames),
                    "columns": columns,
                    "row_count": len(dict_rows),
                    "rows": dict_rows,
                }
            )
        finally:
            wb.close()
