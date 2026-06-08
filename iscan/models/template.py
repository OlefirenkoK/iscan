from __future__ import annotations

from datetime import datetime, timezone

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel

from iscan.models.enums import DocType, FieldType


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FieldDef(BaseModel):
    """A single field the admin wants extracted from a given document."""

    name: str                          # JSON key in the AI response, e.g. "first_name"
    type: FieldType = FieldType.string
    label: str | None = None           # human label for the test UI
    required: bool = True
    options: list[str] | None = None   # allowed values for FieldType.enum


class DocumentTemplate(Document):
    """
    Admin-managed extraction template, keyed by (country, doc_type).

    Holds the dynamic field set, the extraction prompt and a version, so every
    extraction result can be traced back to the exact prompt that produced it.
    """

    country: str                       # ISO 3166-1 alpha-2, uppercase (e.g. "UA", "BR")
    doc_type: DocType
    fields: list[FieldDef]
    prompt: str
    version: int = 1
    enabled_fraud_levels: list[str] = Field(default_factory=lambda: ["ai_vision"])
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)

    class Settings:
        name = "document_templates"
        indexes = [
            IndexModel(
                [("country", ASCENDING), ("doc_type", ASCENDING)],
                unique=True,
                name="uq_country_doctype",
            )
        ]
