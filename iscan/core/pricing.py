from __future__ import annotations

from iscan.providers.base import TokenUsage

# USD price per 1,000,000 tokens, keyed by a model-name prefix.
# These are list prices (text/vision tokens) and only used for a rough cost
# estimate in the admin panel — keep them easy to edit as prices change.
# Matching is longest-prefix-wins, so put more specific names first if needed.
_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    # OpenAI GPT-5 family
    "gpt-5.5-pro": (15.0, 120.0),
    "gpt-5.5": (1.25, 10.0),
    "gpt-5.4": (1.25, 10.0),
    "gpt-5-mini": (0.25, 2.0),
    "gpt-5-nano": (0.05, 0.40),
    "gpt-5": (1.25, 10.0),
    # OpenAI GPT-4 family
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.5, 10.0),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.0, 8.0),
    # OpenAI o-series reasoning
    "o4-mini": (1.10, 4.40),
    "o3-mini": (1.10, 4.40),
    "o3": (2.0, 8.0),
    "o1-mini": (1.10, 4.40),
    "o1": (15.0, 60.0),
    # Google Gemini
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-1.5-pro": (1.25, 5.0),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.5-pro": (1.25, 10.0),
    # Offline demo provider — free.
    "mock": (0.0, 0.0),
}


def _rates_for(model: str) -> tuple[float, float] | None:
    """Return (input_per_1M, output_per_1M) for a model, by longest prefix match."""
    m = model.lower().strip()
    best: tuple[int, tuple[float, float]] | None = None
    for prefix, rates in _PRICING_PER_1M.items():
        if m.startswith(prefix) and (best is None or len(prefix) > best[0]):
            best = (len(prefix), rates)
    return best[1] if best else None


def compute_cost(model: str, usage: TokenUsage | None) -> float | None:
    """
    Estimate the USD cost of a call from its token usage.

    Returns None when the model isn't in the price table (unknown cost) so the
    UI can show "—" rather than a misleading $0.00.
    """
    if usage is None:
        return None
    rates = _rates_for(model)
    if rates is None:
        return None
    in_rate, out_rate = rates
    return (usage.input_tokens * in_rate + usage.output_tokens * out_rate) / 1_000_000


def is_priced(model: str) -> bool:
    return _rates_for(model) is not None
