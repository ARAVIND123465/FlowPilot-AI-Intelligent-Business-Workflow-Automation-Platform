from collections.abc import Callable
from typing import Any

SimulationHandler = Callable[[dict[str, Any]], dict[str, Any]]


def simulate_google_sheets_read_rows(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "google_sheets",
        "action": "read_rows",
        "spreadsheet_id": args.get("spreadsheet_id"),
        "sheet_name": args.get("sheet_name") or "Sheet1",
        "data": {
            "columns": ["order_id", "customer", "customer_email", "amount"],
            "rows": [
                {
                    "order_id": "ORD-001",
                    "customer": "Customer A",
                    "customer_email": "customer.a@example.com",
                    "amount": 149.0,
                },
                {
                    "order_id": "ORD-001",
                    "customer": "Customer A",
                    "customer_email": "customer.a@example.com",
                    "amount": 149.0,
                },
                {
                    "order_id": "ORD-002",
                    "customer": "Customer B",
                    "customer_email": "customer.b@example.com",
                    "amount": 299.0,
                },
            ],
            "dataset_reference": "sim_ds_sheets_001",
        },
        "external_execution": False,
        "notice": "Simulated response only. No live Google Sheets API call was performed.",
    }


def simulate_google_sheets_get_columns(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "google_sheets",
        "action": "get_columns",
        "spreadsheet_id": args.get("spreadsheet_id"),
        "sheet_name": args.get("sheet_name") or "Sheet1",
        "data": {"columns": ["order_id", "customer", "customer_email", "amount"]},
        "external_execution": False,
        "notice": "Simulated response only. No live Google Sheets API call was performed.",
    }


def simulate_google_sheets_write_approval(action: str, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "approval_required",
        "tool": "google_sheets",
        "action": action,
        "approval_required": True,
        "external_execution": False,
        "message": (
            f"Simulated approval gate: '{action}' modifies external Google Sheets records and requires "
            "human approval before execution."
        ),
    }


def simulate_gmail_draft_email(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "gmail",
        "action": "draft_email",
        "data": {
            "draft_preview": {
                "recipient": args.get("recipient"),
                "subject": args.get("subject"),
                "body": args.get("body"),
                "attachments": args.get("attachments") or [],
            },
            "synced_to_gmail": False,
        },
        "external_execution": False,
        "notice": "Simulated local draft preview only. No draft was created in any Gmail account.",
    }


def simulate_gmail_send_email(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "approval_required",
        "tool": "gmail",
        "action": "send_email",
        "approval_required": True,
        "external_execution": False,
        "proposed_recipient": args.get("recipient"),
        "proposed_subject": args.get("subject"),
        "message": (
            "Simulated approval gate: sending external email via Gmail is a high-risk action requiring "
            "human approval. No email was sent."
        ),
    }


def simulate_slack_send_message(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "approval_required",
        "tool": "slack",
        "action": "send_message",
        "approval_required": True,
        "external_execution": False,
        "proposed_channel_id": args.get("channel_id"),
        "message": (
            "Simulated approval gate: posting external Slack notifications requires human approval. "
            "No Slack message was posted."
        ),
    }


def simulate_slack_notify_channel(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "approval_required",
        "tool": "slack",
        "action": "notify_channel",
        "approval_required": True,
        "external_execution": False,
        "proposed_channel_id": args.get("channel_id"),
        "message": (
            "Simulated approval gate: notifying a Slack channel requires human approval. "
            "No Slack notification was posted."
        ),
    }


def simulate_google_drive_upload_file(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "approval_required",
        "tool": "google_drive",
        "action": "upload_file",
        "approval_required": True,
        "external_execution": False,
        "proposed_folder_id": args.get("folder_id"),
        "proposed_file_name": args.get("file_name"),
        "message": (
            "Simulated approval gate: uploading files to Google Drive modifies external storage and "
            "requires human approval. No file was uploaded."
        ),
    }


def simulate_google_drive_list_files(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "google_drive",
        "action": "list_files",
        "data": {
            "folder_id": args.get("folder_id") or "root",
            "files": [
                {"file_id": "drv_001", "name": "Q4_Orders_Summary.xlsx"},
                {"file_id": "drv_002", "name": "Monthly_Sales_Report.csv"},
            ],
        },
        "external_execution": False,
        "notice": "Simulated Google Drive listing only. No live Drive API call was made.",
    }


def simulate_google_drive_read_file(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "google_drive",
        "action": "read_file",
        "data": {
            "file_id": args.get("file_id"),
            "file_name": "simulated_drive_document.csv",
            "file_reference": "sim_ds_drive_001",
        },
        "external_execution": False,
        "notice": "Simulated Google Drive file read only.",
    }


def simulate_csv_processor_read_csv(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "csv_processor",
        "action": "read_csv",
        "data": {
            "file_reference": args.get("file_reference"),
            "columns": ["order_id", "customer_name", "customer_email", "unit_price"],
            "row_count": 3,
            "dataset_reference": "sim_ds_csv_001",
        },
        "external_execution": False,
        "notice": "Simulated CSV read only using synthetic test metadata.",
    }


def simulate_csv_or_excel_generic(tool: str, action: str, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": tool,
        "action": action,
        "data": {
            "file_reference": args.get("file_reference"),
            "is_valid": True,
            "missing_columns": [],
            "dataset_reference": f"sim_ds_{tool}_001",
        },
        "external_execution": False,
        "notice": f"Simulated {tool}.{action} response using synthetic test data.",
    }


def simulate_excel_processor_read_excel(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "excel_processor",
        "action": "read_excel",
        "data": {
            "file_reference": args.get("file_reference"),
            "sheets": ["Orders", "Summary"],
            "selected_sheet": args.get("sheet_name") or "Orders",
            "row_count": 4,
            "dataset_reference": "sim_ds_excel_001",
        },
        "external_execution": False,
        "notice": "Simulated Excel workbook read using synthetic test metadata.",
    }


def simulate_data_validation_detect_duplicates(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "data_validation",
        "action": "detect_duplicates",
        "data": {
            "dataset_reference": args.get("dataset_reference"),
            "matching_columns": args.get("matching_columns"),
            "duplicate_count": 1,
            "duplicate_groups": [
                {"key": "ORD-001", "occurrences": 2, "customer": "Customer A"}
            ],
        },
        "external_execution": False,
        "notice": "Simulated duplicate detection completed on synthetic records only.",
    }


def simulate_data_validation_generic(action: str, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "data_validation",
        "action": action,
        "data": {
            "dataset_reference": args.get("dataset_reference"),
            "valid_count": 2,
            "invalid_count": 0,
            "proposed_dataset_reference": "sim_ds_deduped_001",
        },
        "external_execution": False,
        "notice": f"Simulated data_validation.{action} completed on synthetic records (source untouched).",
    }


def simulate_report_generator_generate_summary(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "report_generator",
        "action": "generate_summary",
        "data": {
            "report_reference": "sim_rep_summary_001",
            "report_name": args.get("report_name"),
            "report_format": args.get("report_format") or "json",
            "record_count": 3,
            "summary": {
                "unique_orders": 2,
                "duplicate_orders_flagged": 1,
            },
        },
        "external_execution": False,
        "notice": "Simulated report generation only. No actual report file was written.",
    }


def simulate_report_generator_generic(action: str, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "simulated",
        "tool": "report_generator",
        "action": action,
        "data": {
            "report_reference": f"sim_rep_{action}_001",
            "report_name": args.get("report_name"),
            "report_format": args.get("report_format") or "json",
            "record_count": 3,
        },
        "external_execution": False,
        "notice": f"Simulated {action} only. No file was written.",
    }


# Explicit allowlisted handler mapping (never use eval, exec, or dynamic getattr)
SIMULATION_HANDLERS: dict[str, SimulationHandler] = {
    "google_sheets_read_rows": simulate_google_sheets_read_rows,
    "google_sheets_get_columns": simulate_google_sheets_get_columns,
    "google_sheets_append_rows": lambda args: simulate_google_sheets_write_approval("append_rows", args),
    "google_sheets_update_rows": lambda args: simulate_google_sheets_write_approval("update_rows", args),
    "gmail_draft_email": simulate_gmail_draft_email,
    "gmail_send_email": simulate_gmail_send_email,
    "slack_send_message": simulate_slack_send_message,
    "slack_notify_channel": simulate_slack_notify_channel,
    "google_drive_upload_file": simulate_google_drive_upload_file,
    "google_drive_list_files": simulate_google_drive_list_files,
    "google_drive_read_file": simulate_google_drive_read_file,
    "csv_processor_read_csv": simulate_csv_processor_read_csv,
    "csv_processor_validate_columns": lambda args: simulate_csv_or_excel_generic("csv_processor", "validate_columns", args),
    "csv_processor_extract_rows": lambda args: simulate_csv_or_excel_generic("csv_processor", "extract_rows", args),
    "excel_processor_read_excel": simulate_excel_processor_read_excel,
    "excel_processor_list_sheets": lambda args: simulate_csv_or_excel_generic("excel_processor", "list_sheets", args),
    "excel_processor_validate_columns": lambda args: simulate_csv_or_excel_generic("excel_processor", "validate_columns", args),
    "excel_processor_extract_rows": lambda args: simulate_csv_or_excel_generic("excel_processor", "extract_rows", args),
    "data_validation_validate_records": lambda args: simulate_data_validation_generic("validate_records", args),
    "data_validation_detect_duplicates": simulate_data_validation_detect_duplicates,
    "data_validation_filter_duplicates": lambda args: simulate_data_validation_generic("filter_duplicates", args),
    "data_validation_identify_missing_values": lambda args: simulate_data_validation_generic("identify_missing_values", args),
    "data_validation_validate_email_format": lambda args: simulate_data_validation_generic("validate_email_format", args),
    "report_generator_generate_summary": simulate_report_generator_generate_summary,
    "report_generator_generate_validation_report": lambda args: simulate_report_generator_generic("generate_validation_report", args),
    "report_generator_generate_duplicate_report": lambda args: simulate_report_generator_generic("generate_duplicate_report", args),
}
