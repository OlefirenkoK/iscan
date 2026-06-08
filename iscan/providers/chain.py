from __future__ import annotations

import time
from dataclasses import dataclass

from iscan.core.config import Settings
from iscan.core.pricing import compute_cost
from iscan.models.enums import AICallPurpose
from iscan.models.job import AICallRecord
from iscan.models.template import FieldDef
from iscan.providers.base import AIProvider, ImagePayload, ProviderError
from iscan.providers.gemini_provider import GeminiProvider
from iscan.providers.mock_provider import MockProvider
from iscan.providers.openai_provider import OpenAIProvider


@dataclass
class ProviderResult:
    raw: str
    records: list[AICallRecord]   # one record per attempt (incl. failed fallbacks)


class AllProvidersFailed(ProviderError):
    pass


class ProviderChain:
    """Tries providers in order, falling back to the next one on failure."""

    def __init__(self, providers: list[AIProvider]) -> None:
        self.providers = providers

    async def complete(
        self,
        *,
        purpose: AICallPurpose,
        prompt: str,
        images: list[ImagePayload],
        json_mode: bool = True,
        fields: list[FieldDef] | None = None,
        prompt_version: int | None = None,
    ) -> ProviderResult:
        if not self.providers:
            raise AllProvidersFailed(
                "No AI providers configured. Set ISCAN_OPENAI_API_KEY / "
                "ISCAN_GOOGLE_API_KEY, or ISCAN_USE_MOCK=true."
            )

        records: list[AICallRecord] = []
        for provider in self.providers:
            started = time.perf_counter()
            try:
                completion = await provider.complete(
                    purpose=purpose,
                    prompt=prompt,
                    images=images,
                    json_mode=json_mode,
                    fields=fields,
                )
                usage = completion.usage
                records.append(
                    AICallRecord(
                        purpose=purpose,
                        provider=provider.name,
                        model=provider.model,
                        prompt_version=prompt_version,
                        raw_response=completion.text,
                        duration_ms=int((time.perf_counter() - started) * 1000),
                        input_tokens=usage.input_tokens if usage else None,
                        output_tokens=usage.output_tokens if usage else None,
                        total_tokens=usage.total_tokens if usage else None,
                        cost_usd=compute_cost(provider.model, usage),
                    )
                )
                return ProviderResult(raw=completion.text, records=records)
            except ProviderError as exc:
                records.append(
                    AICallRecord(
                        purpose=purpose,
                        provider=provider.name,
                        model=provider.model,
                        prompt_version=prompt_version,
                        duration_ms=int((time.perf_counter() - started) * 1000),
                        error=str(exc),
                    )
                )
                continue

        raise AllProvidersFailed(
            f"All providers failed for {purpose.value}: "
            + "; ".join(f"{r.provider}={r.error}" for r in records)
        )


def build_provider_chain(settings: Settings) -> ProviderChain:
    if settings.use_mock:
        return ProviderChain([MockProvider()])

    available: dict[str, AIProvider] = {}
    if settings.openai_api_key:
        available["openai"] = OpenAIProvider(settings.openai_api_key, settings.openai_model)
    if settings.google_api_key:
        available["gemini"] = GeminiProvider(settings.google_api_key, settings.gemini_model)

    ordered = [available[name] for name in settings.provider_order if name in available]
    return ProviderChain(ordered)
