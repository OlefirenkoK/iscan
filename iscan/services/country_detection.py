from __future__ import annotations

from dataclasses import dataclass

from iscan.models.enums import AICallPurpose
from iscan.models.job import AICallRecord
from iscan.prompts.defaults import COUNTRY_DETECTION_PROMPT
from iscan.providers.base import ImagePayload
from iscan.providers.chain import ProviderChain
from iscan.services.parsing import parse_json_object


@dataclass
class CountryDetectionResult:
    country_code: str | None
    confidence: float | None
    records: list[AICallRecord]


async def detect_country(
    chain: ProviderChain, images: list[ImagePayload]
) -> CountryDetectionResult:
    result = await chain.complete(
        purpose=AICallPurpose.country_detection,
        prompt=COUNTRY_DETECTION_PROMPT,
        images=images,
    )
    data = parse_json_object(result.raw)
    code = data.get("country_code")
    return CountryDetectionResult(
        country_code=code.upper() if isinstance(code, str) else None,
        confidence=data.get("confidence"),
        records=result.records,
    )
