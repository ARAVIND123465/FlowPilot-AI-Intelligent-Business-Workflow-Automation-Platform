import csv
import io
import re
from dataclasses import dataclass, field
from typing import Any

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader

from app.ai.rag.document_loader import ValidatedDocumentPayload

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


class RAGExtractionError(Exception):
    """Raised when text cannot be safely extracted from a validated document."""


@dataclass
class ExtractedSegment:
    """Single structural segment (page, section, or row group) with source provenance."""

    text: str
    page_number: int | None = None
    section_heading: str | None = None
    row_reference: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def _decode_utf8_text(raw_bytes: bytes) -> str:
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw_bytes.decode("utf-8", errors="replace")
        except Exception as exc:
            raise RAGExtractionError("Unable to decode text content cleanly.") from exc


def _extract_txt(raw_bytes: bytes) -> list[ExtractedSegment]:
    text = _decode_utf8_text(raw_bytes).strip()
    if not text:
        raise RAGExtractionError("Text document contains no readable characters.")
    return [ExtractedSegment(text=text, section_heading="Document Body")]


def _extract_markdown(raw_bytes: bytes) -> list[ExtractedSegment]:
    raw_text = _decode_utf8_text(raw_bytes)
    lines = raw_text.splitlines()
    segments: list[ExtractedSegment] = []
    current_heading: str | None = "Overview"
    buf: list[str] = []

    for line in lines:
        match = _HEADING_RE.match(line.strip())
        if match:
            if buf and "\n".join(buf).strip():
                segments.append(
                    ExtractedSegment(
                        text="\n".join(buf).strip(),
                        section_heading=current_heading,
                    )
                )
                buf = []
            current_heading = match.group(2).strip()[:200]
            buf.append(line)
        else:
            buf.append(line)

    if buf and "\n".join(buf).strip():
        segments.append(
            ExtractedSegment(
                text="\n".join(buf).strip(),
                section_heading=current_heading,
            )
        )

    if not segments:
        raise RAGExtractionError("Markdown document contains no readable sections.")
    return segments


def _extract_pdf(raw_bytes: bytes) -> list[ExtractedSegment]:
    try:
        reader = PdfReader(io.BytesIO(raw_bytes), strict=False)
    except Exception as exc:
        raise RAGExtractionError("Failed to parse PDF structure safely.") from exc

    segments: list[ExtractedSegment] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            txt = (page.extract_text() or "").strip()
        except Exception:
            txt = ""
        if txt:
            segments.append(
                ExtractedSegment(
                    text=txt,
                    page_number=idx,
                    section_heading=f"Page {idx}",
                )
            )
    if not segments:
        raise RAGExtractionError("PDF document contains no extractable text.")
    return segments


def _extract_docx(raw_bytes: bytes) -> list[ExtractedSegment]:
    try:
        doc = DocxDocument(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise RAGExtractionError("Failed to parse DOCX archive safely.") from exc

    segments: list[ExtractedSegment] = []
    current_heading = "Document Body"
    buf: list[str] = []

    for para in doc.paragraphs:
        txt = (para.text or "").strip()
        if not txt:
            continue
        style_name = (para.style.name if para.style else "") or ""
        if style_name.lower().startswith("heading"):
            if buf:
                segments.append(
                    ExtractedSegment(
                        text="\n".join(buf),
                        section_heading=current_heading,
                    )
                )
                buf = []
            current_heading = txt[:200]
        else:
            buf.append(txt)

    if buf:
        segments.append(
            ExtractedSegment(
                text="\n".join(buf),
                section_heading=current_heading,
            )
        )

    # Also extract plain cell text from tables without executing embedded formulas
    for t_idx, table in enumerate(doc.tables, start=1):
        table_lines: list[str] = []
        for r_idx, row in enumerate(table.rows, start=1):
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                table_lines.append(f"Row {r_idx}: " + " | ".join(cells))
        if table_lines:
            segments.append(
                ExtractedSegment(
                    text="\n".join(table_lines),
                    section_heading=f"Table {t_idx}",
                )
            )

    if not segments:
        raise RAGExtractionError("DOCX document contains no readable paragraphs or tables.")
    return segments


def _extract_csv(raw_bytes: bytes) -> list[ExtractedSegment]:
    raw_text = _decode_utf8_text(raw_bytes)
    reader = csv.reader(io.StringIO(raw_text))
    rows = list(reader)
    if not rows:
        raise RAGExtractionError("CSV document is empty.")

    headers = [h.strip() for h in rows[0]]
    data_rows = rows[1:] if len(rows) > 1 else []
    segments: list[ExtractedSegment] = []

    if not data_rows:
        segments.append(
            ExtractedSegment(
                text="CSV Columns: " + ", ".join(headers),
                section_heading="CSV Header",
                row_reference="row 1",
            )
        )
        return segments

    batch_size = 10
    for start in range(0, len(data_rows), batch_size):
        batch = data_rows[start : start + batch_size]
        lines: list[str] = []
        for offset, row in enumerate(batch):
            row_num = start + offset + 2
            pairs = []
            for col_idx, val in enumerate(row):
                col_name = headers[col_idx] if col_idx < len(headers) and headers[col_idx] else f"col_{col_idx+1}"
                pairs.append(f"{col_name}: {val.strip()}")
            lines.append(f"[Row {row_num}] " + "; ".join(pairs))
        first_row = start + 2
        last_row = start + len(batch) + 1
        segments.append(
            ExtractedSegment(
                text="\n".join(lines),
                section_heading="CSV Records",
                row_reference=f"rows {first_row}-{last_row}",
            )
        )
    return segments


def _extract_xlsx(raw_bytes: bytes) -> list[ExtractedSegment]:
    try:
        wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise RAGExtractionError("Failed to read Excel workbook safely.") from exc

    segments: list[ExtractedSegment] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue
            headers = [str(c).strip() if c is not None else f"col_{i+1}" for i, c in enumerate(rows[0])]
            data_rows = rows[1:]
            if not data_rows:
                segments.append(
                    ExtractedSegment(
                        text=f"Sheet '{sheet_name}' Headers: " + ", ".join(headers),
                        section_heading=sheet_name[:200],
                        row_reference="row 1",
                    )
                )
                continue
            batch_size = 10
            for start in range(0, len(data_rows), batch_size):
                batch = data_rows[start : start + batch_size]
                lines: list[str] = []
                for offset, row in enumerate(batch):
                    row_num = start + offset + 2
                    pairs = []
                    for col_idx, val in enumerate(row):
                        col_name = headers[col_idx] if col_idx < len(headers) else f"col_{col_idx+1}"
                        if val is not None and str(val).strip() != "":
                            pairs.append(f"{col_name}: {str(val).strip()}")
                    if pairs:
                        lines.append(f"[{sheet_name} Row {row_num}] " + "; ".join(pairs))
                if lines:
                    first_row = start + 2
                    last_row = start + len(batch) + 1
                    segments.append(
                        ExtractedSegment(
                            text="\n".join(lines),
                            section_heading=sheet_name[:200],
                            row_reference=f"{sheet_name}:rows {first_row}-{last_row}",
                        )
                    )
    finally:
        wb.close()

    if not segments:
        raise RAGExtractionError("Excel workbook contains no extractable cell content.")
    return segments


def extract_document_segments(payload: ValidatedDocumentPayload) -> list[ExtractedSegment]:
    """Dispatch safe text extraction by validated document type."""
    extractors = {
        "txt": _extract_txt,
        "md": _extract_markdown,
        "pdf": _extract_pdf,
        "docx": _extract_docx,
        "csv": _extract_csv,
        "xlsx": _extract_xlsx,
    }
    fn = extractors.get(payload.file_type)
    if fn is None:
        raise RAGExtractionError(f"Unsupported file type '{payload.file_type}' for extraction.")
    return fn(payload.raw_bytes)
