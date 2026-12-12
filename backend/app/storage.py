"""Persistence for users and predictions.

Uses MongoDB (motor) when MONGODB_URL is set; otherwise an in-memory store so the
app still runs for local demos (data is lost on restart).
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from .config import settings

log = logging.getLogger(__name__)


def now() -> datetime:
    return datetime.now(timezone.utc)


class MemoryStore:
    kind = "memory"

    def __init__(self) -> None:
        self.users: dict[str, dict[str, Any]] = {}
        self.predictions: dict[str, dict[str, Any]] = {}

    async def init(self) -> None:
        log.warning("MONGODB_URL not set - using in-memory storage (data is lost on restart).")

    async def create_user(self, user: dict[str, Any]) -> bool:
        if user["email"] in self.users:
            return False
        self.users[user["email"]] = {**user, "_id": uuid.uuid4().hex}
        return True

    async def get_user(self, email: str) -> dict[str, Any] | None:
        return self.users.get(email)

    async def add_prediction(self, record: dict[str, Any]) -> str:
        pid = uuid.uuid4().hex
        self.predictions[pid] = {**record, "_id": pid}
        return pid

    async def get_prediction(self, pid: str, owner: str) -> dict[str, Any] | None:
        rec = self.predictions.get(pid)
        return rec if rec and rec["owner"] == owner else None

    async def list_predictions(self, owner: str, limit: int, skip: int) -> list[dict[str, Any]]:
        recs = sorted((r for r in self.predictions.values() if r["owner"] == owner),
                      key=lambda r: r["created_at"], reverse=True)
        return recs[skip:skip + limit]

    async def delete_prediction(self, pid: str, owner: str) -> bool:
        if await self.get_prediction(pid, owner):
            del self.predictions[pid]
            return True
        return False

    async def ping(self) -> bool:
        return True


class MongoStore:
    kind = "mongodb"

    def __init__(self, url: str, db_name: str) -> None:
        from motor.motor_asyncio import AsyncIOMotorClient

        self.client = AsyncIOMotorClient(url, serverSelectionTimeoutMS=5000, uuidRepresentation="standard")
        self.db = self.client[db_name]
        self.users = self.db["users"]
        self.predictions = self.db["predictions"]

    async def init(self) -> None:
        await self.users.create_index("email", unique=True)
        await self.predictions.create_index([("owner", 1), ("created_at", -1)])

    async def create_user(self, user: dict[str, Any]) -> bool:
        from pymongo.errors import DuplicateKeyError

        try:
            await self.users.insert_one({**user, "_id": uuid.uuid4().hex})
            return True
        except DuplicateKeyError:
            return False

    async def get_user(self, email: str) -> dict[str, Any] | None:
        return await self.users.find_one({"email": email})

    async def add_prediction(self, record: dict[str, Any]) -> str:
        pid = uuid.uuid4().hex
        await self.predictions.insert_one({**record, "_id": pid})
        return pid

    async def get_prediction(self, pid: str, owner: str) -> dict[str, Any] | None:
        return await self.predictions.find_one({"_id": pid, "owner": owner})

    async def list_predictions(self, owner: str, limit: int, skip: int) -> list[dict[str, Any]]:
        cursor = (self.predictions.find({"owner": owner}, {"original_jpeg": 0, "heatmap_jpeg": 0})
                  .sort("created_at", -1).skip(skip).limit(limit))
        return [r async for r in cursor]

    async def delete_prediction(self, pid: str, owner: str) -> bool:
        res = await self.predictions.delete_one({"_id": pid, "owner": owner})
        return res.deleted_count == 1

    async def ping(self) -> bool:
        try:
            await self.client.admin.command("ping")
            return True
        except Exception:
            return False


def make_store() -> MemoryStore | MongoStore:
    if settings.mongodb_url:
        return MongoStore(settings.mongodb_url, settings.database_name)
    return MemoryStore()


store = make_store()
