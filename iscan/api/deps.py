from __future__ import annotations

from fastapi import HTTPException, UploadFile

# image content types we accept
_ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB per photo


async def read_validated_image(file: UploadFile) -> tuple[str, bytes, str]:
    """Validate one uploaded photo, return (filename, data, content_type)."""
    content_type = file.content_type or "application/octet-stream"
    if content_type not in _ALLOWED_MIME:
        raise HTTPException(
            status_code=415,
            detail=f"unsupported file type '{content_type}' for {file.filename}",
        )
    data = await file.read()
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"{file.filename} exceeds 10 MB limit",
        )
    if not data:
        raise HTTPException(status_code=400, detail=f"{file.filename} is empty")
    return file.filename or "upload", data, content_type
