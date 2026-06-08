from __future__ import annotations

from fastapi import APIRouter, HTTPException

from iscan.api.schemas import TemplateUpsertRequest
from iscan.models.enums import DocType
from iscan.models.template import DocumentTemplate
from iscan.repositories import templates as templates_repo
from iscan.repositories.util import jsonable

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.get("")
async def list_templates():
    items = await templates_repo.list_templates()
    return [jsonable(i) for i in items]


@router.get("/{country}/{doc_type}")
async def get_template(country: str, doc_type: DocType):
    tpl = await templates_repo.get_template(country, doc_type)
    if tpl is None:
        raise HTTPException(status_code=404, detail="template not found")
    return jsonable(tpl)


@router.put("")
async def upsert_template(req: TemplateUpsertRequest):
    template = DocumentTemplate(
        country=req.country.upper(),
        doc_type=req.doc_type,
        prompt=req.prompt,
        fields=req.fields,
        enabled_fraud_levels=req.enabled_fraud_levels,
    )
    saved = await templates_repo.upsert_template(template)
    return jsonable(saved)
