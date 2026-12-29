"""Repository for Discord users and member verification records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection


class UserRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table_users = "discord_users"
        self._table_verifs = "member_verifications"

    async def get_user(self, user_id: str | int) -> dict[str, Any] | None:
        uid = str(user_id)
        cache_key = f"user:{uid}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._conn.get_row(self._table_users, uid)
        if data:
            self._cache.set(cache_key, data, ttl_seconds=300.0, tags={f"user:{uid}"})
        return data

    async def upsert_user(
        self,
        user_id: str | int,
        username: str,
        display_name: str | None = None,
        avatar_url: str | None = None,
        bot: bool = False,
        joined_at: str | None = None,
    ) -> dict[str, Any]:
        uid = str(user_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "user_id": uid,
            "username": username,
            "display_name": display_name or username,
            "avatar_url": avatar_url or "",
            "bot": bot,
            "updated_at": now_iso,
        }
        if joined_at:
            payload["joined_at"] = joined_at

        data = await self._conn.upsert_row(self._table_users, uid, payload)
        self._cache.set(f"user:{uid}", data, ttl_seconds=300.0, tags={f"user:{uid}"})
        return data

    async def get_verification(self, user_id: str | int) -> dict[str, Any] | None:
        uid = str(user_id)
        cache_key = f"verif:{uid}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._conn.get_row(self._table_verifs, uid)
        if data:
            self._cache.set(cache_key, data, ttl_seconds=120.0, tags={f"user:{uid}"})
        return data

    async def mark_verified(
        self,
        user_id: str | int,
        real_name: str,
        cursive_nickname: str,
        gender: str | None = None,
        birthday_date: str | None = None,
    ) -> dict[str, Any]:
        uid = str(user_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "user_id": uid,
            "real_name": real_name,
            "cursive_nickname": cursive_nickname,
            "gender": gender or "",
            "birthday_date": birthday_date or "",
            "is_verified": True,
            "verified_at": now_iso,
            "verification_step": "verified",
        }
        data = await self._conn.upsert_row(self._table_verifs, uid, payload)
        self._cache.set(f"verif:{uid}", data, ttl_seconds=300.0, tags={f"user:{uid}"})
        return data

    async def set_real_name(
        self,
        user_id: str | int,
        real_name: str,
        cursive_nickname: str,
    ) -> dict[str, Any]:
        """Record a staff-assigned real name without altering verification state.

        Only the name columns are sent: ``update_row`` is a partial update, so an
        existing ``is_verified`` / ``verification_step`` survives untouched, and a
        row created here falls back to the schema defaults (unverified, pending).
        """
        uid = str(user_id)
        payload = {
            "user_id": uid,
            "real_name": real_name,
            "cursive_nickname": cursive_nickname,
        }
        data = await self._conn.upsert_row(self._table_verifs, uid, payload)
        self._cache.set(f"verif:{uid}", data, ttl_seconds=300.0, tags={f"user:{uid}"})
        return data

    async def set_verification_state(
        self,
        user_id: str | int,
        state: str,
        reason: str = "",
    ) -> dict[str, Any]:
        uid = str(user_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        is_ver = (state == "verified")
        payload: dict[str, Any] = {
            "user_id": uid,
            "verification_step": state,
            "is_verified": is_ver,
        }
        if is_ver:
            payload["verified_at"] = now_iso
        data = await self._conn.upsert_row(self._table_verifs, uid, payload)
        self._cache.set(f"verif:{uid}", data, ttl_seconds=120.0, tags={f"user:{uid}"})
        return data

    async def update_verification_reminder(
        self,
        user_id: str | int,
        step: str,
        reminder_count: int,
        threat_deadline_iso: str | None = None,
    ) -> dict[str, Any]:
        uid = str(user_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "user_id": uid,
            "verification_step": step,
            "reminder_count": reminder_count,
            "last_reminded_at": now_iso,
        }
        if threat_deadline_iso:
            payload["threat_deadline"] = threat_deadline_iso

        data = await self._conn.upsert_row(self._table_verifs, uid, payload)
        self._cache.set(f"verif:{uid}", data, ttl_seconds=120.0, tags={f"user:{uid}"})
        return data

    async def list_unverified(self, limit: int = 100) -> list[dict[str, Any]]:
        queries = [Query.equal("is_verified", False), Query.limit(limit)]
        return await self._conn.list_rows(self._table_verifs, queries=queries)
