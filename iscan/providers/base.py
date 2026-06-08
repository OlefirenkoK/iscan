from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from iscan.models.enums import AICallPurpose
from iscan.models.template import FieldDef


@dataclass
class ImagePayload:
    data: bytes
    mime_type: str


@dataclass
class TokenUsage:
    """Token counts reported by a provider for a single call."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


@dataclass
class ProviderCompletion:
    """A provider's reply: the raw model text plus token usage (if reported)."""

    text: str
    usage: TokenUsage | None = None


class ProviderError(Exception):
    """Raised when a provider call fails (network, HTTP error, bad output)."""


class AIProvider(ABC):
    """Common interface for vision-capable LLM providers."""

    name: str
    model: str

    @abstractmethod
    async def complete(
        self,
        *,
        purpose: AICallPurpose,
        prompt: str,
        images: list[ImagePayload],
        json_mode: bool = True,
        fields: list[FieldDef] | None = None,
    ) -> ProviderCompletion:
        """Send prompt + images and return the raw model text (expected JSON) + usage."""
        raise NotImplementedError
