from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from iscan.models.enums import AICallPurpose, Decision, DocType, IssueType, JobStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AICallRecord(BaseModel):
    """Audit record for a single AI call (one per purpose / fallback attempt)."""

    purpose: AICallPurpose
    provider: str
    model: str
    prompt_version: int | None = None
    raw_response: str | None = None
    duration_ms: int | None = None
    error: str | None = None
    # Token usage + estimated cost (None when the provider didn't report usage
    # or the model isn't in the price table).
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    cost_usd: float | None = None


class LevelOutcome(BaseModel):
    """Result of one anti-fraud level."""

    name: str
    score: float
    decision: Decision
    issue_type: IssueType = IssueType.none
    reasons: list[str] = Field(default_factory=list)


class AntiFraudResult(BaseModel):
    score: float                       # aggregated (minimum across levels)
    decision: Decision                 # aggregated (most severe across levels)
    reasons: list[str] = Field(default_factory=list)
    levels: list[LevelOutcome] = Field(default_factory=list)


class FieldValue(BaseModel):
    value: Any | None = None
    confidence: float | None = None


class ExtractionResult(BaseModel):
    template_id: str | None = None
    template_version: int | None = None
    fields: dict[str, FieldValue] = Field(default_factory=dict)


class VerificationJob(Document):
    """Main entity: one document verification request (1..N images)."""

    # input
    doc_type: DocType
    country: str | None = None         # provided by caller, if known
    file_ids: list[str] = Field(default_factory=list)   # GridFS ids (str)
    filenames: list[str] = Field(default_factory=list)

    # processing state
    status: JobStatus = JobStatus.pending
    detected_country: str | None = None   # filled by AI if country was unknown

    # results
    anti_fraud: AntiFraudResult | None = None
    extraction: ExtractionResult | None = None
    ai_calls: list[AICallRecord] = Field(default_factory=list)
    # Sum across all AI calls (for quick display / aggregation).
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    error: str | None = None

    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)

    class Settings:
        name = "verification_jobs"
        indexes = [
            IndexModel([("status", ASCENDING)], name="ix_status"),
            IndexModel([("created_at", DESCENDING)], name="ix_created_at"),
        ]
