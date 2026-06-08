from __future__ import annotations

import base64

import httpx

from iscan.models.enums import AICallPurpose
from iscan.models.template import FieldDef
from iscan.providers.base import (
    AIProvider,
    ImagePayload,
    ProviderCompletion,
    ProviderError,
    TokenUsage,
)

_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float = 120.0) -> None:
        self._api_key = api_key
        self.model = model
        self._timeout = timeout

    async def complete(
        self,
        *,
        purpose: AICallPurpose,
        prompt: str,
        images: list[ImagePayload],
        json_mode: bool = True,
        fields: list[FieldDef] | None = None,
    ) -> ProviderCompletion:
        parts: list[dict] = [{"text": prompt}]
        for img in images:
            parts.append(
                {
                    "inline_data": {
                        "mime_type": img.mime_type,
                        "data": base64.b64encode(img.data).decode(),
                    }
                }
            )

        generation_config: dict = {"temperature": 0}
        if json_mode:
            generation_config["response_mime_type"] = "application/json"

        payload = {"contents": [{"parts": parts}], "generationConfig": generation_config}
        url = f"{_BASE_URL}/{self.model}:generateContent?key={self._api_key}"

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise ProviderError(f"gemini request failed: {exc}") from exc

        if resp.status_code >= 400:
            raise ProviderError(f"gemini HTTP {resp.status_code}: {resp.text[:500]}")

        try:
            body = resp.json()
            parts_out = body["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts_out)
        except (KeyError, IndexError, ValueError) as exc:
            raise ProviderError(f"gemini: unexpected response shape: {exc}") from exc

        usage = None
        u = body.get("usageMetadata")
        if u:
            usage = TokenUsage(
                input_tokens=int(u.get("promptTokenCount", 0)),
                output_tokens=int(u.get("candidatesTokenCount", 0)),
                total_tokens=int(u.get("totalTokenCount", 0)),
            )
        return ProviderCompletion(text=text, usage=usage)
