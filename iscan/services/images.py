from __future__ import annotations

import io
import logging

logger = logging.getLogger("iscan.images")

# Image formats every provider (OpenAI, Gemini) accepts directly.
PROVIDER_SAFE_MIME = {"image/png", "image/jpeg", "image/gif", "image/webp"}
# Formats we accept on upload but must transcode before sending to a provider.
NEEDS_TRANSCODE_MIME = {"image/heic", "image/heif"}

_heif_registered = False


def _ensure_heif_opener() -> None:
    """Register pillow-heif's HEIF/HEIC opener with Pillow (idempotent)."""
    global _heif_registered
    if _heif_registered:
        return
    import pillow_heif

    pillow_heif.register_heif_opener()
    _heif_registered = True


def normalize_for_providers(
    data: bytes, content_type: str, filename: str
) -> tuple[bytes, str, str]:
    """
    Return image bytes in a format every vision provider accepts.

    HEIC/HEIF is transcoded to JPEG; already-supported formats pass through
    untouched. On any decode failure the original bytes are returned unchanged,
    so a corrupt upload still reaches the provider (which yields a clearer error
    than we could here) instead of breaking the request.
    """
    ct = (content_type or "").lower()
    if ct not in NEEDS_TRANSCODE_MIME:
        return data, content_type, filename

    try:
        from PIL import Image

        _ensure_heif_opener()
        with Image.open(io.BytesIO(data)) as im:
            rgb = im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=90)
        out = buf.getvalue()
        stem = filename.rsplit(".", 1)[0] if "." in filename else filename
        logger.info(
            "transcoded %s (%s): %d -> %d bytes (jpeg)", filename, ct, len(data), len(out)
        )
        return out, "image/jpeg", f"{stem}.jpg"
    except Exception as exc:  # noqa: BLE001 - never block an upload on transcode trouble
        logger.warning("HEIC transcode failed for %s: %s; using original bytes", filename, exc)
        return data, content_type, filename
