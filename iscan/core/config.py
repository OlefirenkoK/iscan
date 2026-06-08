from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """App configuration, loaded from environment / .env (prefix ISCAN_)."""

    # Mongo
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "iscan"

    # AI providers
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o"
    google_api_key: str | None = None
    gemini_model: str = "gemini-1.5-flash"
    provider_order: Annotated[list[str], NoDecode] = ["openai", "gemini"]
    use_mock: bool = False

    # Anti-fraud thresholds
    approve_threshold: float = 0.8
    review_threshold: float = 0.7

    # Worker
    poll_interval_seconds: int = 3

    # Startup
    seed_templates: bool = True

    model_config = SettingsConfigDict(
        env_prefix="ISCAN_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("provider_order", mode="before")
    @classmethod
    def _split_csv(cls, v):
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v


# Fields the admin panel may override at runtime (persisted in Mongo, layered on
# top of the .env-loaded defaults). Bootstrap fields (mongo_*, seed_templates)
# are intentionally excluded — they only matter at process start.
RUNTIME_TUNABLE_FIELDS: frozenset[str] = frozenset(
    {
        "openai_api_key",
        "openai_model",
        "google_api_key",
        "gemini_model",
        "provider_order",
        "use_mock",
        "approve_threshold",
        "review_threshold",
        "poll_interval_seconds",
    }
)


@lru_cache
def get_settings() -> Settings:
    return Settings()
