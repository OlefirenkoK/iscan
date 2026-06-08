from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from iscan.models.enums import AICallPurpose, FieldType
from iscan.models.job import AICallRecord, ExtractionResult, FieldValue
from iscan.models.template import DocumentTemplate
from iscan.prompts.defaults import build_extraction_prompt
from iscan.providers.base import ImagePayload
from iscan.providers.chain import ProviderChain
from iscan.services.parsing import normalize_date, parse_json_object


@dataclass
class ExtractionOutput:
    result: ExtractionResult
    records: list[AICallRecord]


def _coerce_field(raw: Any) -> tuple[Any, float | None]:
    """Accept either {"value":..,"confidence":..} or a bare value."""
    if isinstance(raw, dict) and ("value" in raw or "confidence" in raw):
        return raw.get("value"), raw.get("confidence")
    return raw, None


async def run_extraction(
    chain: ProviderChain,
    images: list[ImagePayload],
    template: DocumentTemplate,
    template_id: str | None,
) -> ExtractionOutput:
    prompt = build_extraction_prompt(template)
    result = await chain.complete(
        purpose=AICallPurpose.extraction,
        prompt=prompt,
        images=images,
        fields=template.fields,
        prompt_version=template.version,
    )
    try:
        data = parse_json_object(result.raw)
    except ValueError:
        # Model returned empty / non-JSON content. Degrade to all-null fields
        # rather than failing the whole job — the raw response stays in the
        # audit log, and anti-fraud has already produced a verdict. Genuine
        # provider/network errors raise earlier (in chain.complete) and still fail.
        data = {}

    fields: dict[str, FieldValue] = {}
    for fdef in template.fields:
        value, confidence = _coerce_field(data.get(fdef.name))
        if fdef.type is FieldType.date and value:
            value = normalize_date(value)
        fields[fdef.name] = FieldValue(value=value, confidence=confidence)

    return ExtractionOutput(
        result=ExtractionResult(
            template_id=template_id,
            template_version=template.version,
            fields=fields,
        ),
        records=result.records,
    )
