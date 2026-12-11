import json
import re
from typing import Any

from app.ai.structured_output.exceptions import StructuredOutputParseError

_CODE_FENCE_PATTERN = re.compile(
    r"^\s*```(?:json)?\s*(.*?)\s*```\s*$",
    re.DOTALL | re.IGNORECASE,
)


def parse_json_payload(raw_text: str) -> dict[str, Any]:
    """Parse raw LLM output into a JSON object, rejecting empty or malformed payloads."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise StructuredOutputParseError("The model returned an empty JSON payload.")

    candidate = raw_text.strip()
    fence_match = _CODE_FENCE_PATTERN.match(candidate)
    if fence_match:
        candidate = fence_match.group(1).strip()

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise StructuredOutputParseError(
            "The model output could not be parsed as valid JSON."
        ) from exc

    if not isinstance(parsed, dict):
        raise StructuredOutputParseError(
            "Structured workflow output must be a JSON object."
        )

    return parsed
