from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from iscan.api.deps import read_validated_image
from iscan.api.schemas import JobCreatedResponse
from iscan.models.enums import DocType
from iscan.repositories import jobs as jobs_repo
from iscan.repositories.util import jsonable
from iscan.services.images import normalize_for_providers
from iscan.services.storage import save_image

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


async def create_job_from_uploads(
    doc_type: DocType, country: str | None, files: list[UploadFile]
) -> str:
    if not files:
        raise HTTPException(status_code=400, detail="at least one image is required")

    file_ids: list[str] = []
    filenames: list[str] = []
    for f in files:
        filename, data, content_type = await read_validated_image(f)
        # HEIC/HEIF -> JPEG so the stored bytes work with every vision provider.
        data, content_type, filename = normalize_for_providers(data, content_type, filename)
        file_id = await save_image(filename=filename, data=data, content_type=content_type)
        file_ids.append(file_id)
        filenames.append(filename)

    return await jobs_repo.create_job(
        doc_type=doc_type,
        country=country.upper() if country else None,
        file_ids=file_ids,
        filenames=filenames,
    )


@router.post("", response_model=JobCreatedResponse)
async def create_job(
    doc_type: DocType = Form(...),
    country: str | None = Form(default=None),
    files: list[UploadFile] = File(...),
):
    job_id = await create_job_from_uploads(doc_type, country, files)
    return JobCreatedResponse(id=job_id, status="pending")


@router.get("/{job_id}")
async def get_job(job_id: str):
    job = await jobs_repo.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return jsonable(job)


@router.get("")
async def list_jobs(limit: int = 50):
    items = await jobs_repo.list_jobs(limit=limit)
    return [jsonable(i) for i in items]
