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

_API_URL = "https://api.openai.com/v1/chat/completions"


class OpenAIProvider(AIProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str, timeout: float = 120.0) -> None:
        self._api_key = api_key
        self.model = model
        self._timeout = timeout

    def _supports_custom_temperature(self) -> bool:
        # GPT-5 family and the o-series reasoning models only accept the default
        # temperature; sending temperature=0 makes the API return HTTP 400.
        m = self.model.lower()
        return not m.startswith(("gpt-5", "o1", "o3", "o4"))

    async def complete(
        self,
        *,
        purpose: AICallPurpose,
        prompt: str,
        images: list[ImagePayload],
        json_mode: bool = True,
        fields: list[FieldDef] | None = None,
    ) -> ProviderCompletion:
        content: list[dict] = [{"type": "text", "text": prompt}]
        for img in images:
            b64 = base64.b64encode(img.data).decode()
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{img.mime_type};base64,{b64}"},
                }
            )

        payload: dict = {
            "model": self.model,
            "messages": [{"role": "user", "content": content}],
        }
        if self._supports_custom_temperature():
            payload["temperature"] = 0
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self._api_key}"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(_API_URL, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise ProviderError(f"openai request failed: {exc}") from exc

        if resp.status_code >= 400:
            raise ProviderError(f"openai HTTP {resp.status_code}: {resp.text[:500]}")

        try:
            body = resp.json()
            text = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError) as exc:
            raise ProviderError(f"openai: unexpected response shape: {exc}") from exc

        usage = None
        u = body.get("usage")
        if u:
            usage = TokenUsage(
                input_tokens=int(u.get("prompt_tokens", 0)),
                output_tokens=int(u.get("completion_tokens", 0)),
                total_tokens=int(u.get("total_tokens", 0)),
            )
        return ProviderCompletion(text=text, usage=usage)
