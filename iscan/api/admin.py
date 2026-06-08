from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from iscan.core.config import get_settings
from iscan.models.enums import DocType, FieldType
from iscan.models.template import DocumentTemplate, FieldDef
from iscan.providers.chain import build_provider_chain
from iscan.repositories import app_settings as app_settings_repo
from iscan.repositories import jobs as jobs_repo
from iscan.repositories import templates as templates_repo
from iscan.repositories.util import jsonable
from iscan.services.antifraud import available_levels

router = APIRouter(prefix="/admin", tags=["admin"])
_TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))

# Default for fields whose value we never echo back to the browser.
_KEY_FIELDS = ("openai_api_key", "google_api_key")


def _mask(value: str | None) -> str | None:
    """Mask a secret for display: keep only a hint of the tail."""
    if not value:
        return None
    return f"••••••••{value[-4:]}" if len(value) > 4 else "••••"


def _clamp01(raw: str | None, fallback: float) -> float:
    try:
        return max(0.0, min(1.0, float(raw)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return fallback


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
@router.get("", response_class=HTMLResponse)
async def admin_index(request: Request):
    base = get_settings()
    eff = await app_settings_repo.get_effective_settings()
    overrides = await app_settings_repo.get_overrides()
    chain = build_provider_chain(eff)

    settings_view = {
        "use_mock": eff.use_mock,
        "provider_order": ", ".join(eff.provider_order),
        "openai_model": eff.openai_model,
        "gemini_model": eff.gemini_model,
        "openai_api_key": _mask(eff.openai_api_key),
        "google_api_key": _mask(eff.google_api_key),
        "approve_threshold": eff.approve_threshold,
        "review_threshold": eff.review_threshold,
        "poll_interval_seconds": eff.poll_interval_seconds,
    }

    provider_status = {
        "mode": "mock" if eff.use_mock else "live",
        "active": [p.name for p in chain.providers],
        "openai_key": bool(eff.openai_api_key),
        "gemini_key": bool(eff.google_api_key),
    }

    tpls = [jsonable(t) for t in await templates_repo.list_templates()]
    usage = await jobs_repo.usage_summary()

    return templates.TemplateResponse(
        request,
        "admin/index.html",
        {
            "settings": settings_view,
            "overridden": sorted(overrides.keys()),
            "provider_status": provider_status,
            "mongo": {"uri": base.mongo_uri, "db": base.mongo_db},
            "templates": tpls,
            "template_count": len(tpls),
            "usage": usage,
        },
    )


# --------------------------------------------------------------------------- #
# Token usage / spend
# --------------------------------------------------------------------------- #
@router.get("/usage", response_class=HTMLResponse)
async def admin_usage(request: Request):
    usage = await jobs_repo.usage_summary()
    jobs = [jsonable(j) for j in await jobs_repo.list_jobs(limit=100)]
    return templates.TemplateResponse(
        request,
        "admin/usage.html",
        {"usage": usage, "jobs": jobs},
    )


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
@router.post("/settings")
async def save_settings(request: Request):
    form = await request.form()
    base = get_settings()
    current = await app_settings_repo.get_overrides()

    # Only store fields that genuinely differ from the .env defaults, so the
    # "overridden" badges and "Reset" stay meaningful.
    desired: dict = {}

    def keep_if_diff(field: str, value) -> None:
        if value != getattr(base, field):
            desired[field] = value

    order = [p.strip() for p in str(form.get("provider_order", "")).split(",") if p.strip()]
    keep_if_diff("use_mock", form.get("use_mock") == "on")
    keep_if_diff("provider_order", order or base.provider_order)
    keep_if_diff("openai_model", str(form.get("openai_model") or base.openai_model).strip())
    keep_if_diff("gemini_model", str(form.get("gemini_model") or base.gemini_model).strip())
    keep_if_diff("approve_threshold", _clamp01(form.get("approve_threshold"), base.approve_threshold))
    keep_if_diff("review_threshold", _clamp01(form.get("review_threshold"), base.review_threshold))

    # API keys: a blank field means "leave unchanged" — we never round-trip the
    # secret to the browser, so preserve any existing override.
    for key in _KEY_FIELDS:
        val = str(form.get(key) or "").strip()
        if val:
            keep_if_diff(key, val)
        elif key in current:
            desired[key] = current[key]

    # Worker poll interval — apply live by rescheduling the running job.
    try:
        poll = max(1, int(form.get("poll_interval_seconds")))  # type: ignore[arg-type]
        keep_if_diff("poll_interval_seconds", poll)
        scheduler = getattr(request.app.state, "scheduler", None)
        if scheduler is not None:
            scheduler.reschedule_job("poll_pending_jobs", trigger="interval", seconds=poll)
    except (TypeError, ValueError):
        pass

    await app_settings_repo.replace_overrides(desired)
    return RedirectResponse(url="/admin", status_code=303)


@router.post("/settings/reset")
async def reset_settings():
    await app_settings_repo.clear_overrides()
    return RedirectResponse(url="/admin", status_code=303)


# --------------------------------------------------------------------------- #
# Templates
# --------------------------------------------------------------------------- #
def _editor_context(template: dict | None) -> dict:
    return {
        "template": template,
        "doc_types": [d.value for d in DocType],
        "field_types": [t.value for t in FieldType],
        "fraud_levels": available_levels(),
        "is_new": template is None,
    }


@router.get("/templates/new", response_class=HTMLResponse)
async def new_template(request: Request):
    return templates.TemplateResponse(
        request, "admin/template_form.html", _editor_context(None)
    )


@router.get("/templates/{country}/{doc_type}/edit", response_class=HTMLResponse)
async def edit_template(request: Request, country: str, doc_type: str):
    tpl = jsonable(await templates_repo.get_template(country, doc_type))
    return templates.TemplateResponse(
        request, "admin/template_form.html", _editor_context(tpl)
    )


@router.post("/templates")
async def upsert_template(request: Request):
    form = await request.form()

    names = form.getlist("f_name")
    types = form.getlist("f_type")
    labels = form.getlist("f_label")
    required = form.getlist("f_required")
    options = form.getlist("f_options")

    fields: list[FieldDef] = []
    for i, raw_name in enumerate(names):
        name = raw_name.strip()
        if not name:
            continue
        opts_raw = options[i] if i < len(options) else ""
        opts = [o.strip() for o in str(opts_raw).split(",") if o.strip()]
        fields.append(
            FieldDef(
                name=name,
                type=types[i] if i < len(types) else "string",  # type: ignore[arg-type]
                label=(str(labels[i]).strip() or None) if i < len(labels) else None,
                required=(required[i] == "true") if i < len(required) else True,
                options=opts or None,
            )
        )

    template = DocumentTemplate(
        country=str(form.get("country", "")).strip().upper(),
        doc_type=str(form.get("doc_type", "passport")),  # type: ignore[arg-type]
        prompt=str(form.get("prompt", "")).strip(),
        fields=fields,
        enabled_fraud_levels=form.getlist("fraud_levels") or [],
    )
    await templates_repo.upsert_template(template)
    return RedirectResponse(url="/admin", status_code=303)


@router.post("/templates/{country}/{doc_type}/delete")
async def delete_template(country: str, doc_type: str):
    await templates_repo.delete_template(country, doc_type)
    return RedirectResponse(url="/admin", status_code=303)
