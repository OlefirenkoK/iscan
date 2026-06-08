from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pymongo import ReturnDocument

from iscan.core.db import get_db
from iscan.models.enums import DocType, JobStatus
from iscan.models.job import AICallRecord, AntiFraudResult, ExtractionResult
from iscan.repositories.util import to_object_id

_COLLECTION = "verification_jobs"


def _col():
    return get_db()[_COLLECTION]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _totals(ai_calls: list[AICallRecord]) -> tuple[int, float]:
    """Sum token + cost across a job's AI calls."""
    total_tokens = sum(c.total_tokens or 0 for c in ai_calls)
    total_cost = sum(c.cost_usd or 0.0 for c in ai_calls)
    return total_tokens, total_cost


async def create_job(
    *, doc_type: DocType, country: str | None, file_ids: list[str], filenames: list[str]
) -> str:
    now = _utcnow()
    doc = {
        "doc_type": doc_type.value,
        "country": country,
        "file_ids": file_ids,
        "filenames": filenames,
        "status": JobStatus.pending.value,
        "detected_country": None,
        "anti_fraud": None,
        "extraction": None,
        "ai_calls": [],
        "total_tokens": 0,
        "total_cost_usd": 0.0,
        "error": None,
        "created_at": now,
        "updated_at": now,
    }
    res = await _col().insert_one(doc)
    return str(res.inserted_id)


async def claim_next_pending() -> dict[str, Any] | None:
    """Atomically grab one pending job and flip it to processing."""
    return await _col().find_one_and_update(
        {"status": JobStatus.pending.value},
        {"$set": {"status": JobStatus.processing.value, "updated_at": _utcnow()}},
        sort=[("created_at", 1)],
        return_document=ReturnDocument.AFTER,
    )


async def save_success(
    job_id: str,
    *,
    detected_country: str | None,
    anti_fraud: AntiFraudResult,
    extraction: ExtractionResult,
    ai_calls: list[AICallRecord],
) -> None:
    total_tokens, total_cost = _totals(ai_calls)
    await _col().update_one(
        {"_id": to_object_id(job_id)},
        {
            "$set": {
                "status": JobStatus.done.value,
                "detected_country": detected_country,
                "anti_fraud": anti_fraud.model_dump(mode="json"),
                "extraction": extraction.model_dump(mode="json"),
                "ai_calls": [c.model_dump(mode="json") for c in ai_calls],
                "total_tokens": total_tokens,
                "total_cost_usd": total_cost,
                "updated_at": _utcnow(),
            }
        },
    )


async def save_failure(job_id: str, *, error: str, ai_calls: list[AICallRecord]) -> None:
    total_tokens, total_cost = _totals(ai_calls)
    await _col().update_one(
        {"_id": to_object_id(job_id)},
        {
            "$set": {
                "status": JobStatus.failed.value,
                "error": error,
                "ai_calls": [c.model_dump(mode="json") for c in ai_calls],
                "total_tokens": total_tokens,
                "total_cost_usd": total_cost,
                "updated_at": _utcnow(),
            }
        },
    )


async def get_job(job_id: str) -> dict[str, Any] | None:
    return await _col().find_one({"_id": to_object_id(job_id)})


async def list_jobs(limit: int = 50) -> list[dict[str, Any]]:
    cursor = _col().find().sort("created_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def usage_summary() -> dict[str, Any]:
    """
    Aggregate token + cost spend across all jobs, overall and per model.

    Returns: {"total_jobs", "total_tokens", "total_cost_usd", "by_model": [...]}.
    """
    overall_pipeline = [
        {
            "$group": {
                "_id": None,
                "total_jobs": {"$sum": 1},
                "total_tokens": {"$sum": {"$ifNull": ["$total_tokens", 0]}},
                "total_cost_usd": {"$sum": {"$ifNull": ["$total_cost_usd", 0.0]}},
            }
        }
    ]
    overall_rows = await _col().aggregate(overall_pipeline).to_list(length=1)
    overall = overall_rows[0] if overall_rows else {}

    by_model_pipeline = [
        {"$unwind": "$ai_calls"},
        {
            "$group": {
                "_id": "$ai_calls.model",
                "provider": {"$first": "$ai_calls.provider"},
                "calls": {"$sum": 1},
                "input_tokens": {"$sum": {"$ifNull": ["$ai_calls.input_tokens", 0]}},
                "output_tokens": {"$sum": {"$ifNull": ["$ai_calls.output_tokens", 0]}},
                "total_tokens": {"$sum": {"$ifNull": ["$ai_calls.total_tokens", 0]}},
                "cost_usd": {"$sum": {"$ifNull": ["$ai_calls.cost_usd", 0.0]}},
            }
        },
        {"$sort": {"cost_usd": -1, "total_tokens": -1}},
    ]
    by_model_rows = await _col().aggregate(by_model_pipeline).to_list(length=100)
    by_model = [
        {
            "model": r["_id"],
            "provider": r.get("provider"),
            "calls": r.get("calls", 0),
            "input_tokens": r.get("input_tokens", 0),
            "output_tokens": r.get("output_tokens", 0),
            "total_tokens": r.get("total_tokens", 0),
            "cost_usd": r.get("cost_usd", 0.0),
        }
        for r in by_model_rows
    ]

    return {
        "total_jobs": overall.get("total_jobs", 0),
        "total_tokens": overall.get("total_tokens", 0),
        "total_cost_usd": overall.get("total_cost_usd", 0.0),
        "by_model": by_model,
    }
