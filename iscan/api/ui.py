from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from iscan.api.routes_jobs import create_job_from_uploads
from iscan.models.enums import DocType
from iscan.repositories import jobs as jobs_repo
from iscan.repositories import templates as templates_repo
from iscan.repositories.util import jsonable

router = APIRouter(tags=["ui"])
_TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    tpls = [jsonable(t) for t in await templates_repo.list_templates()]
    jobs = [jsonable(j) for j in await jobs_repo.list_jobs(limit=20)]
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "doc_types": [d.value for d in DocType],
            "templates": tpls,
            "jobs": jobs,
        },
    )


@router.post("/ui/jobs")
async def ui_create_job(
    doc_type: DocType = Form(...),
    country: str | None = Form(default=None),
    files: list[UploadFile] = File(...),
):
    country = (country or "").strip() or None
    job_id = await create_job_from_uploads(doc_type, country, files)
    return RedirectResponse(url=f"/jobs/{job_id}", status_code=303)


@router.get("/jobs/{job_id}", response_class=HTMLResponse)
async def ui_job(request: Request, job_id: str):
    job = jsonable(await jobs_repo.get_job(job_id))
    return templates.TemplateResponse(
        request, "job.html", {"job": job, "job_id": job_id}
    )
