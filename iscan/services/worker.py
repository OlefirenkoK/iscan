from __future__ import annotations

import logging

from iscan.repositories import jobs as jobs_repo
from iscan.services.pipeline import process_job

logger = logging.getLogger("iscan.worker")

# Guard so overlapping scheduler ticks don't double-process.
_running = False


async def poll_pending_jobs(max_per_tick: int = 5) -> None:
    """Claim and process pending jobs. Invoked periodically by AsyncIOScheduler."""
    global _running
    if _running:
        return
    _running = True
    try:
        processed = 0
        while processed < max_per_tick:
            job = await jobs_repo.claim_next_pending()
            if job is None:
                break
            await process_job(job)
            processed += 1
    finally:
        _running = False
