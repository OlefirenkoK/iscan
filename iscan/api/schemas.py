from __future__ import annotations

from pydantic import BaseModel

from iscan.models.enums import DocType
from iscan.models.template import FieldDef


class JobCreatedResponse(BaseModel):
    id: str
    status: str


class TemplateUpsertRequest(BaseModel):
    country: str
    doc_type: DocType
    prompt: str
    fields: list[FieldDef]
    enabled_fraud_levels: list[str] = ["ai_vision"]
