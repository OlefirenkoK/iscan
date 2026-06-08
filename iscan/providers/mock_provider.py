from __future__ import annotations

import json

from iscan.models.enums import AICallPurpose, FieldType
from iscan.models.template import FieldDef
from iscan.providers.base import (
    AIProvider,
    ImagePayload,
    ProviderCompletion,
    TokenUsage,
)


def _estimate_tokens(text: str) -> int:
    """Rough heuristic: ~4 characters per token."""
    return max(1, len(text) // 4)


class MockProvider(AIProvider):
    """
    Offline fake provider so the full pipeline runs without API keys.
    Returns plausible JSON shaped per call purpose. Enable via ISCAN_USE_MOCK=true.
    """

    name = "mock"
    model = "mock-1"

    async def complete(
        self,
        *,
        purpose: AICallPurpose,
        prompt: str,
        images: list[ImagePayload],
        json_mode: bool = True,
        fields: list[FieldDef] | None = None,
    ) -> ProviderCompletion:
        if purpose is AICallPurpose.country_detection:
            text = json.dumps(
                {"country_code": "BR", "country_name": "Brazil", "confidence": 0.95}
            )
        elif purpose is AICallPurpose.anti_fraud:
            text = json.dumps(
                {
                    "score": 0.91,
                    "issue_type": "none",
                    "reasons": ["mock: document appears genuine, no manipulation detected"],
                }
            )
        else:
            # extraction
            out: dict[str, dict] = {}
            for f in fields or []:
                if f.type is FieldType.date:
                    value = "1990-01-01"
                elif f.type is FieldType.number:
                    value = "123456"
                elif f.type is FieldType.enum and f.options:
                    value = f.options[0]
                else:
                    value = f"MOCK_{f.name.upper()}"
                out[f.name] = {"value": value, "confidence": 0.9}
            text = json.dumps(out)

        # Each image is billed by vision models roughly like a chunk of tokens;
        # approximate so the mock pipeline produces non-zero, plausible counts.
        usage = TokenUsage(
            input_tokens=_estimate_tokens(prompt) + 256 * len(images),
            output_tokens=_estimate_tokens(text),
            total_tokens=_estimate_tokens(prompt) + 256 * len(images) + _estimate_tokens(text),
        )
        return ProviderCompletion(text=text, usage=usage)
