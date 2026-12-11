from app.ai.tools.base import ToolDefinition
from app.ai.tools.definitions.csv_processor import CSV_PROCESSOR_TOOL
from app.ai.tools.definitions.data_validation import DATA_VALIDATION_TOOL
from app.ai.tools.definitions.excel_processor import EXCEL_PROCESSOR_TOOL
from app.ai.tools.definitions.gmail import GMAIL_TOOL
from app.ai.tools.definitions.google_drive import GOOGLE_DRIVE_TOOL
from app.ai.tools.definitions.google_sheets import GOOGLE_SHEETS_TOOL
from app.ai.tools.definitions.report_generator import REPORT_GENERATOR_TOOL
from app.ai.tools.definitions.slack import SLACK_TOOL

BUILTIN_TOOL_DEFINITIONS: tuple[ToolDefinition, ...] = (
    GOOGLE_SHEETS_TOOL,
    GMAIL_TOOL,
    SLACK_TOOL,
    GOOGLE_DRIVE_TOOL,
    CSV_PROCESSOR_TOOL,
    EXCEL_PROCESSOR_TOOL,
    DATA_VALIDATION_TOOL,
    REPORT_GENERATOR_TOOL,
)

__all__ = [
    "BUILTIN_TOOL_DEFINITIONS",
    "CSV_PROCESSOR_TOOL",
    "DATA_VALIDATION_TOOL",
    "EXCEL_PROCESSOR_TOOL",
    "GMAIL_TOOL",
    "GOOGLE_DRIVE_TOOL",
    "GOOGLE_SHEETS_TOOL",
    "REPORT_GENERATOR_TOOL",
    "SLACK_TOOL",
]
