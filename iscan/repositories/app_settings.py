from __future__ import annotations

from typing import Any

from iscan.core.config import RUNTIME_TUNABLE_FIELDS, Settings, get_settings
from iscan.core.db import get_db

_COLLECTION = "app_settings"
_SINGLETON_ID = "singleton"


def _col():
    return get_db()[_COLLECTION]


async def get_overrides() -> dict[str, Any]:
    """Return the persisted runtime overrides (only known tunable fields)."""
    doc = await _col().find_one({"_id": _SINGLETON_ID})
    if not doc:
        return {}
    return {k: v for k, v in doc.items() if k in RUNTIME_TUNABLE_FIELDS}


async def replace_overrides(overrides: dict[str, Any]) -> None:
    """Replace the whole override doc; fields not present revert to .env defaults."""
    clean = {k: v for k, v in overrides.items() if k in RUNTIME_TUNABLE_FIELDS}
    if clean:
        await _col().replace_one(
            {"_id": _SINGLETON_ID}, {"_id": _SINGLETON_ID, **clean}, upsert=True
        )
    else:
        await _col().delete_one({"_id": _SINGLETON_ID})


async def clear_overrides() -> None:
    """Drop all overrides, reverting to the .env-loaded defaults."""
    await _col().delete_one({"_id": _SINGLETON_ID})


async def get_effective_settings() -> Settings:
    """Base .env settings with the persisted runtime overrides layered on top."""
    base = get_settings()
    overrides = await get_overrides()
    if not overrides:
        return base
    return base.model_copy(update=overrides)
