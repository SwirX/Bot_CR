"""Repository for XP, leveling, message and voice activity stats."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection
from data.levels import level_from_xp


class StatsRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table = "member_activity_stats"

    async def get_stats(self, user_id: str | int) -> dict[str, Any]:
        uid = str(user_id)
        cache_key = f"stats:{uid}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._conn.get_row(self._table, uid)
        if not data:
            data = {
                "user_id": uid,
                "xp": 0,
                "level": 0,
                "messages_count": 0,
                "voice_seconds": 0,
                "last_active_at": datetime.now(timezone.utc).isoformat(),
            }
        self._cache.set(cache_key, data, ttl_seconds=60.0, tags={f"user:{uid}"})
        return data

    async def bump_counters(
        self,
        user_id: str | int,
        xp_delta: int = 0,
        messages_delta: int = 0,
        voice_seconds_delta: int = 0,
    ) -> dict[str, Any]:
        uid = str(user_id)
        current = await self.get_stats(uid)

        new_xp = max(0, int(current.get("xp", 0)) + xp_delta)
        new_level = level_from_xp(new_xp)
        new_msgs = max(0, int(current.get("messages_count", 0)) + messages_delta)
        new_voice = max(0, int(current.get("voice_seconds", 0)) + voice_seconds_delta)
        now_iso = datetime.now(timezone.utc).isoformat()

        payload = {
            "user_id": uid,
            "xp": new_xp,
            "level": new_level,
            "messages_count": new_msgs,
            "voice_seconds": new_voice,
            "last_active_at": now_iso,
        }

        data = await self._conn.upsert_row(self._table, uid, payload)
        self._cache.set(f"stats:{uid}", data, ttl_seconds=60.0, tags={f"user:{uid}"})
        return data

    async def get_leaderboard(self, metric: str = "xp", limit: int = 10) -> list[dict[str, Any]]:
        cache_key = f"leaderboard:{metric}:{limit}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        order_col = "xp" if metric == "xp" else ("voice_seconds" if metric == "voice" else "messages_count")
        queries = [Query.order_desc(order_col), Query.limit(limit)]

        data = await self._conn.list_rows(self._table, queries=queries)
        self._cache.set(cache_key, data, ttl_seconds=30.0)
        return data
