import hashlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

from app.ai.rag.config import (
    BLOCKED_UNSAFE_EXTENSIONS,
    RAGConfig,
    SUPPORTED_DOCUMENT_EXTENSIONS,
)


class RAGDocumentValidationError(Exception):
    """Raised when an uploaded document violates type, size, or safety checks."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class ValidatedDocumentPayload:
    """Validated file bytes and safe metadata ready for deterministic extraction."""

    safe_filename: str
    file_type: str
    file_size_bytes: int
    sha256_hash: str
    raw_bytes: bytes


_UNSAFE_EXECUTABLE_MAGICS: tuple[bytes, ...] = (
    b"MZ",        # Windows PE/DLL
    b"\x7fELF",   # Linux ELF
    b"\xcf\xfa\xed\xfe",  # macOS Mach-O
    b"#!/",       # Shell shebang script
)

_MAX_ZIP_ENTRIES = 500
_MAX_ZIP_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB zip-bomb ceiling


def _sanitize_filename(filename: str) -> str:
    base = Path(filename or "uploaded_document").name.strip()
    cleaned = "".join(ch for ch in base if ch.isalnum() or ch in "._- ")
    return cleaned or "uploaded_document"


def validate_and_load_document(
    *,
    filename: str,
    raw_bytes: bytes,
    config: RAGConfig | None = None,
) -> ValidatedDocumentPayload:
    """Validate file extension, size limits, magic headers, and compute SHA-256 hash."""
    cfg = config or RAGConfig.from_settings()
    safe_name = _sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext in BLOCKED_UNSAFE_EXTENSIONS:
        raise RAGDocumentValidationError(
            "UNSAFE_FILE_TYPE",
            f"Macro-enabled or executable file type '{ext}' is blocked for security.",
            status_code=400,
        )

    if ext not in SUPPORTED_DOCUMENT_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_DOCUMENT_EXTENSIONS))
        raise RAGDocumentValidationError(
            "UNSUPPORTED_FILE_TYPE",
            f"File extension '{ext or 'none'}' is unsupported. Supported types: {supported}.",
            status_code=400,
        )

    size = len(raw_bytes)
    if size == 0:
        raise RAGDocumentValidationError(
            "EMPTY_FILE",
            "Uploaded document is empty.",
            status_code=400,
        )

    if size > cfg.max_file_size_bytes:
        raise RAGDocumentValidationError(
            "FILE_TOO_LARGE",
            f"Document exceeds maximum allowed size of {cfg.max_file_size_bytes} bytes.",
            status_code=413,
        )

    for magic in _UNSAFE_EXECUTABLE_MAGICS:
        if raw_bytes.startswith(magic):
            raise RAGDocumentValidationError(
                "UNSAFE_FILE_CONTENT",
                "Uploaded file matches an executable binary signature and was rejected.",
                status_code=400,
            )

    if ext == ".pdf" and not raw_bytes.lstrip().startswith(b"%PDF"):
        raise RAGDocumentValidationError(
            "INVALID_PDF_HEADER",
            "File with .pdf extension does not contain a valid %PDF header.",
            status_code=400,
        )

    if ext in {".docx", ".xlsx"}:
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                infos = zf.infolist()
                if len(infos) > _MAX_ZIP_ENTRIES:
                    raise RAGDocumentValidationError(
                        "UNSAFE_ARCHIVE",
                        "Office archive contains too many entries.",
                        status_code=400,
                    )
                total_uncompressed = sum(info.file_size for info in infos)
                if total_uncompressed > _MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise RAGDocumentValidationError(
                        "UNSAFE_ARCHIVE_SIZE",
                        "Office archive uncompressed size exceeds safety ceiling.",
                        status_code=400,
                    )
                for info in infos:
                    lower_entry = info.filename.lower()
                    if "vbaproject.bin" in lower_entry or lower_entry.endswith(".bin"):
                        raise RAGDocumentValidationError(
                            "MACRO_PAYLOAD_BLOCKED",
                            "Embedded macro project detected inside Office file and rejected.",
                            status_code=400,
                        )
        except RAGDocumentValidationError:
            raise
        except zipfile.BadZipFile as exc:
            raise RAGDocumentValidationError(
                "CORRUPT_OFFICE_FILE",
                f"Uploaded {ext} file is not a valid OpenXML archive.",
                status_code=400,
            ) from exc

    file_type = ext.lstrip(".")
    if file_type == "markdown":
        file_type = "md"

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    return ValidatedDocumentPayload(
        safe_filename=safe_name,
        file_type=file_type,
        file_size_bytes=size,
        sha256_hash=sha256_hash,
        raw_bytes=raw_bytes,
    )
