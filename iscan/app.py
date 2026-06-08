from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI

from iscan.api import admin, routes_jobs, routes_templates, ui
from iscan.core.config import get_settings
from iscan.core.db import close_db, init_db
from iscan.prompts.defaults import demo_templates
from iscan.repositories import templates as templates_repo
from iscan.services.worker import poll_pending_jobs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("iscan")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await init_db(settings)
    logger.info("connected to mongo db=%s", settings.mongo_db)

    if settings.seed_templates:
        n = await templates_repo.seed_if_empty(demo_templates())
        if n:
            logger.info("seeded %d demo template(s)", n)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        poll_pending_jobs,
        "interval",
        seconds=settings.poll_interval_seconds,
        id="poll_pending_jobs",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    app.state.scheduler = scheduler
    logger.info("worker scheduler started (every %ss)", settings.poll_interval_seconds)

    try:
        yield
    finally:
        scheduler.shutdown(wait=False)
        await close_db()
        logger.info("shutdown complete")


app = FastAPI(title="iscan", version="0.1.0", lifespan=lifespan)
app.include_router(routes_jobs.router)
app.include_router(routes_templates.router)
app.include_router(admin.router)
app.include_router(ui.router)


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok"}
