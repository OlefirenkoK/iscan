from __future__ import annotations

import json
from typing import Any

from dateutil import parser as date_parser


def parse_json_object(text: str) -> dict[str, Any]:
    """Best-effort extraction of a JSON object from a model response."""
    if text is None:
        raise ValueError("empty response")
    cleaned = text.strip()

    # strip ```json ... ``` fences
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    # narrow to the outermost { ... }
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


def normalize_date(value: Any) -> Any:
    """Normalize a date-ish value to ISO-8601 (YYYY-MM-DD); leave as-is on failure."""
    if value in (None, ""):
        return value
    try:
        # dayfirst=True: most non-US documents use DD/MM/YYYY
        dt = date_parser.parse(str(value), dayfirst=True, fuzzy=True)
        return dt.date().isoformat()
    except (ValueError, OverflowError, TypeError):
        return value
