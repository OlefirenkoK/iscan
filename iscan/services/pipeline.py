from __future__ import annotations

import logging
from typing import Any

from iscan.models.enums import Decision
from iscan.models.job import AICallRecord, ExtractionResult
from iscan.models.template import DocumentTemplate
from iscan.providers.chain import build_provider_chain
from iscan.repositories import app_settings as app_settings_repo
from iscan.repositories import jobs as jobs_repo
from iscan.repositories import templates as templates_repo
from iscan.services.antifraud import run_antifraud
from iscan.services.country_detection import detect_country
from iscan.services.extraction import run_extraction
from iscan.services.storage import load_images

logger = logging.getLogger("iscan.pipeline")


class PipelineError(Exception):
    pass


async def process_job(job: dict[str, Any]) -> None:
    """
    Run the full verification flow for one (already-claimed) job:
      1. load images from GridFS
      2. detect country if unknown
      3. pick the DocumentTemplate for (country, doc_type)
      4. run anti-fraud and extraction (independent AI calls)
      5. persist results
    """
    job_id = str(job["_id"])
    settings = await app_settings_repo.get_effective_settings()
    chain = build_provider_chain(settings)
    ai_calls: list[AICallRecord] = []

    try:
        images = await load_images(job.get("file_ids", []))
        if not images:
            raise PipelineError("no images attached to job")

        # 2. country
        country = job.get("country")
        detected_country = None
        if not country:
            detection = await detect_country(chain, images)
            ai_calls.extend(detection.records)
            if not detection.country_code:
                raise PipelineError("could not determine document country")
            country = detection.country_code
            detected_country = detection.country_code

        # 3. template
        tpl_doc = await templates_repo.get_template(country, job["doc_type"])
        if tpl_doc is None:
            raise PipelineError(
                f"no template configured for country={country} doc_type={job['doc_type']}"
            )
        template_id = str(tpl_doc["_id"])
        template = DocumentTemplate.model_validate(tpl_doc)

        # 4. anti-fraud
        af = await run_antifraud(chain, images, template.enabled_fraud_levels, settings)
        ai_calls.extend(af.records)

        # 5. extraction — skip when the image isn't a usable document (fraud, or
        #    quality too low to assess): there is nothing reliable to read off it.
        if af.result.decision in (Decision.reject, Decision.retake):
            extraction = ExtractionResult(
                template_id=template_id, template_version=template.version
            )
            logger.info(
                "job %s: extraction skipped (decision=%s)", job_id, af.result.decision.value
            )
        else:
            ex = await run_extraction(chain, images, template, template_id)
            ai_calls.extend(ex.records)
            extraction = ex.result

        # 6. persist
        await jobs_repo.save_success(
            job_id,
            detected_country=detected_country,
            anti_fraud=af.result,
            extraction=extraction,
            ai_calls=ai_calls,
        )
        logger.info("job %s done: decision=%s", job_id, af.result.decision.value)

    except Exception as exc:  # noqa: BLE001 - we want to record any failure on the job
        logger.exception("job %s failed", job_id)
        await jobs_repo.save_failure(job_id, error=str(exc), ai_calls=ai_calls)
