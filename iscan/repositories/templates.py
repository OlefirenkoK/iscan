from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from iscan.core.db import get_db
from iscan.models.enums import DocType
from iscan.models.template import DocumentTemplate

_COLLECTION = "document_templates"


def _col():
    return get_db()[_COLLECTION]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def get_template(country: str, doc_type: DocType | str) -> dict[str, Any] | None:
    dt = doc_type.value if isinstance(doc_type, DocType) else doc_type
    return await _col().find_one({"country": country.upper(), "doc_type": dt})


async def list_templates() -> list[dict[str, Any]]:
    return await _col().find().sort([("country", 1), ("doc_type", 1)]).to_list(length=500)


async def upsert_template(template: DocumentTemplate) -> dict[str, Any]:
    """Create or update a template by (country, doc_type); bumps version on update."""
    doc_type = template.doc_type.value
    country = template.country.upper()
    payload = template.model_dump(mode="json", exclude={"id"})
    payload["country"] = country
    payload["doc_type"] = doc_type
    payload["updated_at"] = _utcnow()

    existing = await _col().find_one({"country": country, "doc_type": doc_type})
    if existing:
        payload["version"] = int(existing.get("version", 1)) + 1
        payload["created_at"] = existing.get("created_at", _utcnow())
        await _col().update_one({"_id": existing["_id"]}, {"$set": payload})
        return await _col().find_one({"_id": existing["_id"]})

    payload.setdefault("created_at", _utcnow())
    res = await _col().insert_one(payload)
    return await _col().find_one({"_id": res.inserted_id})


async def delete_template(country: str, doc_type: DocType | str) -> bool:
    """Delete a template by (country, doc_type). Returns True if one was removed."""
    dt = doc_type.value if isinstance(doc_type, DocType) else doc_type
    res = await _col().delete_one({"country": country.upper(), "doc_type": dt})
    return res.deleted_count > 0


async def seed_if_empty(templates: list[DocumentTemplate]) -> int:
    """Insert demo templates only when none exist. Returns number inserted."""
    if await _col().count_documents({}) > 0:
        return 0
    inserted = 0
    for tpl in templates:
        await upsert_template(tpl)
        inserted += 1
    return inserted
