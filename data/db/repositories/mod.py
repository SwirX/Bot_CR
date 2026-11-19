"""Repository for moderation actions and warning histories."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection


class ModerationRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table = "moderation_actions"

    async def log_action(
        self,
        target_user_id: str | int,
        moderator_user_id: str | int,
        action_type: str,
        reason: str,
        expires_at_iso: str | None = None,
    ) -> dict[str, Any]:
        action_id = f"act_{uuid.uuid4().hex[:16]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "action_id": action_id,
            "target_user_id": str(target_user_id),
            "moderator_user_id": str(moderator_user_id),
            "action_type": action_type,
            "reason": reason,
            "created_at": now_iso,
            "expires_at": expires_at_iso,
            "is_active": True,
        }
        data = await self._conn.create_row(self._table, action_id, payload)
        self._cache.invalidate_tag(f"mod:{target_user_id}")
        return data

    async def get_history(self, target_user_id: str | int, limit: int = 20) -> list[dict[str, Any]]:
        uid = str(target_user_id)
        cache_key = f"mod_hist:{uid}:{limit}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        queries = [Query.equal("target_user_id", uid), Query.order_desc("created_at"), Query.limit(limit)]
        data = await self._conn.list_rows(self._table, queries=queries)
        self._cache.set(cache_key, data, ttl_seconds=60.0, tags={f"mod:{uid}"})
        return data

    async def clear_active_warnings(self, target_user_id: str | int) -> int:
        uid = str(target_user_id)
        queries = [Query.equal("target_user_id", uid), Query.equal("action_type", "warn"), Query.equal("is_active", True)]
        rows = await self._conn.list_rows(self._table, queries=queries)
        cleared = 0
        for row in rows:
            row_id = row.get("$id") or row.get("id") or row.get("action_id")
            if row_id:
                await self._conn.update_row(self._table, row_id, {"is_active": False})
                cleared += 1

        self._cache.invalidate_tag(f"mod:{uid}")
        return cleared
