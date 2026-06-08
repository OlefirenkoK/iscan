from __future__ import annotations

from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorGridFSBucket
from pymongo import AsyncMongoClient

from iscan.core.config import Settings
from iscan.models.job import VerificationJob
from iscan.models.template import DocumentTemplate

# Motor client — used for actual read/write/update queries and GridFS.
_motor_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None

# PyMongo async client — used ONLY by Beanie 2 to declare schema and build indexes.
_beanie_client: AsyncMongoClient | None = None


async def init_db(settings: Settings) -> None:
    """
    Connect to Mongo.

    Two thin clients against the same database:
      * Beanie (pymongo AsyncMongoClient) — declares document schema + indexes only.
      * Motor — runs all queries / GridFS in the repositories.
    """
    global _motor_client, _db, _beanie_client

    _motor_client = AsyncIOMotorClient(settings.mongo_uri)
    _db = _motor_client[settings.mongo_db]

    _beanie_client = AsyncMongoClient(settings.mongo_uri)
    await init_beanie(
        database=_beanie_client[settings.mongo_db],
        document_models=[VerificationJob, DocumentTemplate],
    )


def get_db() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("Database is not initialized. Call init_db() first.")
    return _db


def get_bucket() -> AsyncIOMotorGridFSBucket:
    """GridFS bucket for storing document images (ships with motor, no extra plugins)."""
    return AsyncIOMotorGridFSBucket(get_db())


async def close_db() -> None:
    global _motor_client, _db, _beanie_client
    if _motor_client is not None:
        _motor_client.close()
    if _beanie_client is not None:
        await _beanie_client.close()
    _motor_client = None
    _db = None
    _beanie_client = None
