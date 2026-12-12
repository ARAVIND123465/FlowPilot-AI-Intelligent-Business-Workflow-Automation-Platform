import hashlib
import json
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]

EXTERNAL_PLANNED_TOOLS: frozenset[str] = frozenset(
    {"google_sheets", "gmail", "slack", "google_drive"}
)


class ExecutionSecurityError(Exception):
    """Raised when an execution violates sandbox, external-safety, or policy boundaries."""

    def __init__(self, code: str, message: str, status_code: int = 403) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def get_sandbox_root(settings: Settings | None = None) -> Path:
    """Return resolved local sandbox directory for safe synthetic file execution."""
    cfg = settings or get_settings()
    rel = (cfg.LOCAL_EXECUTION_SANDBOX_DIR or "sample_data").strip()
    root = (BACKEND_ROOT / rel).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_sandbox_path(file_reference: str, *, settings: Settings | None = None, must_exist: bool = True) -> Path:
    """Resolve a user/step file reference strictly inside the configured local sandbox."""
    raw = (file_reference or "").strip()
    if not raw:
        raise ExecutionSecurityError("INVALID_FILE_REFERENCE", "File path reference cannot be empty.", 400)
    if "\x00" in raw:
        raise ExecutionSecurityError("INVALID_FILE_REFERENCE", "Null byte not permitted in path.", 400)

    p = Path(raw)
    if p.is_absolute():
        raise ExecutionSecurityError(
            "PATH_TRAVERSAL_BLOCKED",
            "Absolute filesystem paths outside the local sandbox are not permitted.",
            403,
        )

    root = get_sandbox_root(settings)
    # Strip optional leading sample_data/ prefix so both 'orders.csv' and 'sample_data/orders.csv' work cleanly
    sandbox_name = root.name
    if raw.startswith(f"{sandbox_name}/"):
        raw = raw[len(sandbox_name) + 1 :]

    candidate = (root / raw).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ExecutionSecurityError(
            "PATH_TRAVERSAL_BLOCKED",
            f"Path '{file_reference}' escapes local execution sandbox.",
            403,
        ) from exc

    if must_exist and not candidate.exists():
        raise ExecutionSecurityError(
            "FILE_NOT_FOUND",
            f"Synthetic file '{raw}' does not exist in local sandbox.",
            404,
        )
    return candidate


def canonical_digest(payload: Any) -> str:
    """Compute a deterministic SHA-256 digest over JSON-serializable structures."""
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def ensure_local_execution_policy(*, settings: Settings | None = None) -> None:
    """Enforce that real external operations remain disabled until auth & OAuth gates pass."""
    cfg = settings or get_settings()
    if cfg.EXTERNAL_EXECUTION_ENABLED:
        raise ExecutionSecurityError(
            "PRODUCTION_GATES_MISSING",
            "Real external execution cannot be enabled before authentication, tenant isolation, and OAuth gates are implemented.",
            403,
        )
