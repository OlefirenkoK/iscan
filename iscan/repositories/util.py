from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from bson import ObjectId


def to_object_id(value: str | ObjectId) -> ObjectId:
    return value if isinstance(value, ObjectId) else ObjectId(value)


def jsonable(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert a Mongo document into a JSON-serialisable dict (ObjectId/datetime -> str)."""
    if doc is None:
        return None

    def _convert(obj: Any) -> Any:
        if isinstance(obj, ObjectId):
            return str(obj)
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, dict):
            return {k: _convert(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_convert(v) for v in obj]
        return obj

    out = _convert(doc)
    if "_id" in out:
        out["id"] = out.pop("_id")
    return out
