"""Repository for bot system settings."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection


class SettingsRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table = "system_settings"

    async def get_setting(self, key: str, default: str | None = None) -> str | None:
        cache_key = f"setting:{key}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        row = await self._conn.get_row(self._table, key)
        if not row:
            return default
        val = str(row.get("setting_value", default))
        self._cache.set(cache_key, val, ttl_seconds=300.0)
        return val

    async def set_setting(self, key: str, value: str, description: str = "") -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "setting_key": key,
            "setting_value": value,
            "updated_at": now_iso,
            "description": description,
        }
        await self._conn.upsert_row(self._table, key, payload)
        self._cache.set(f"setting:{key}", value, ttl_seconds=300.0)
