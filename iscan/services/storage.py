from __future__ import annotations

from iscan.core.db import get_bucket
from iscan.providers.base import ImagePayload
from iscan.repositories.util import to_object_id


async def save_image(*, filename: str, data: bytes, content_type: str) -> str:
    """Store one image in GridFS, return its file id as a string."""
    bucket = get_bucket()
    file_id = await bucket.upload_from_stream(
        filename, data, metadata={"content_type": content_type}
    )
    return str(file_id)


async def load_image(file_id: str) -> ImagePayload:
    bucket = get_bucket()
    stream = await bucket.open_download_stream(to_object_id(file_id))
    data = await stream.read()
    content_type = (stream.metadata or {}).get("content_type", "image/jpeg")
    return ImagePayload(data=data, mime_type=content_type)


async def load_images(file_ids: list[str]) -> list[ImagePayload]:
    return [await load_image(fid) for fid in file_ids]
