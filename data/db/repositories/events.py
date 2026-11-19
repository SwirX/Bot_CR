"""Repository for club events and competitions."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection


class EventRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table = "events_and_competitions"

    async def get_event(self, item_id: str) -> dict[str, Any] | None:
        return await self._conn.get_row(self._table, item_id.strip())

    async def create_event(
        self,
        title: str,
        organizer_user_id: str | int,
        starts_at_iso: str,
        ends_at_iso: str | None = None,
        item_type: str = "event",
        location: str = "Discord / Robotics Club",
        description: str = "",
    ) -> dict[str, Any]:
        item_id = f"evt_{uuid.uuid4().hex[:16]}"
        payload = {
            "item_id": item_id,
            "item_type": item_type,
            "title": title,
            "description": description,
            "location": location,
            "starts_at": starts_at_iso,
            "ends_at": ends_at_iso,
            "organizer_user_id": str(organizer_user_id),
            "status": "upcoming",
        }
        data = await self._conn.create_row(self._table, item_id, payload)
        self._cache.invalidate_tag("events")
        return data

    async def list_events(self, status: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        queries = [Query.limit(limit), Query.order_asc("starts_at")]
        if status:
            queries.append(Query.equal("status", status))
        return await self._conn.list_rows(self._table, queries=queries)

    async def update_status(self, item_id: str, status: str) -> dict[str, Any]:
        data = await self._conn.update_row(self._table, item_id.strip(), {"status": status})
        self._cache.invalidate_tag("events")
        return data

    async def delete_event(self, item_id: str) -> bool:
        await self._conn.delete_row(self._table, item_id.strip())
        self._cache.invalidate_tag("events")
        return True
