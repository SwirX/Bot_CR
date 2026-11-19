"""Read-only reader for external club_os member data.

Provides strictly read-only access to verify member identities against
the production application database via either the fn_get_member Function
(recommended production path) or fallback direct row queries.
Enforces strict output field whitelisting and zero mutation surface.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from appwrite.query import Query

import config
from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection
from data.names import name_similarity

LOG = logging.getLogger("bot.db.club_os_reader")

APPROVED_MEMBER_FIELDS = {"member_id", "display_name", "lifecycle", "unit"}


def sanitize_member_output(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    """Ensure no unapproved personal or sensitive fields escape reader boundary."""
    if not raw:
        return None
    mid = raw.get("member_id") or raw.get("$id") or raw.get("id") or ""
    return {
        "member_id": str(mid),
        "display_name": str(raw.get("display_name", "")),
        "lifecycle": str(raw.get("lifecycle", "active")),
        "unit": str(raw.get("unit", raw.get("cell", ""))),
    }


class ClubOsReader:
    """Strictly read-only reader for the external club_os application database."""

    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._database_id = getattr(config, "CLUB_OS_DATABASE_ID", "club_os")
        self._fn_id = getattr(config, "APPWRITE_GET_MEMBER_FUNCTION_ID", "")

    async def _call_function(self, action: str, **kwargs: Any) -> dict[str, Any] | None:
        """Call fn_get_member Appwrite function with payload and optional secret."""
        if not self._fn_id:
            return None
        secret = getattr(config, "FUNCTION_INVOCATION_SECRET", os.getenv("FUNCTION_INVOCATION_SECRET", ""))
        payload: dict[str, Any] = {"action": action, **kwargs}
        if secret:
            payload["secret"] = secret
        try:
            res = await self._conn.execute(
                self._conn.client.call,
                "post",
                f"/functions/{self._fn_id}/executions",
                params={"body": json.dumps(payload), "async": False, "method": "POST"},
            )
            body_str = res.get("responseBody", "")
            if not body_str:
                return None
            parsed = json.loads(body_str)
            if not parsed.get("ok"):
                LOG.warning("fn_get_member execution returned error: %s", parsed.get("error"))
                return None
            return parsed
        except Exception as exc:
            LOG.error("Failed to execute fn_get_member: %s", exc)
            return None

    async def get_member(self, member_id: str) -> dict[str, Any] | None:
        cache_key = f"club_os_m:{member_id}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        # Prefer micro-service function if configured
        if self._fn_id:
            fn_res = await self._call_function("get_member_by_id", member_id=member_id)
            if fn_res:
                member = sanitize_member_output(fn_res.get("member"))
                if member:
                    self._cache.set(cache_key, member, ttl_seconds=600.0)
                return member

        # Fallback to direct read
        data = await self._conn.get_row("members", member_id, database_id=self._database_id)
        sanitized = sanitize_member_output(data)
        if sanitized:
            self._cache.set(cache_key, sanitized, ttl_seconds=600.0)
        return sanitized

    async def list_members(self, limit: int = 200) -> list[dict[str, Any]]:
        cache_key = f"club_os_members_list:{limit}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._conn.list_rows("members", queries=[Query.limit(limit)], database_id=self._database_id)
        sanitized_list = [s for r in data if (s := sanitize_member_output(r)) is not None]
        self._cache.set(cache_key, sanitized_list, ttl_seconds=300.0)
        return sanitized_list

    async def lookup_member_by_name(self, query: str) -> list[dict[str, Any]]:
        """Look up member candidates by name query via fn_get_member or local search."""
        query_clean = query.strip()
        if not query_clean:
            return []

        if self._fn_id:
            fn_res = await self._call_function("lookup_member_by_name", query=query_clean)
            if fn_res and "members" in fn_res:
                return [s for c in fn_res["members"] if (s := sanitize_member_output(c)) is not None]

        # Fallback to local listing and query containment
        members = await self.list_members()
        q_lower = query_clean.lower()
        return [m for m in members if q_lower in m.get("display_name", "").lower()]

    async def match_real_name(self, candidate_name: str, threshold: float = 0.75) -> dict[str, Any] | None:
        """Find the closest matching member in club_os by name similarity."""
        name = candidate_name.strip()
        if len(name) < 3:
            return None

        # Prefer function lookup_member_by_name if configured
        if self._fn_id:
            fn_res = await self._call_function("lookup_member_by_name", query=name)
            if fn_res and "members" in fn_res:
                candidates = fn_res["members"]
                best_record = None
                best_score = 0.0
                for c in candidates:
                    clean = sanitize_member_output(c)
                    if not clean:
                        continue
                    score = name_similarity(candidate_name, clean.get("display_name", ""))
                    if score > best_score and score >= threshold:
                        best_score = score
                        best_record = clean
                return best_record

        # Fallback to listing and local similarity matching
        members = await self.list_members()
        best_record = None
        best_score = 0.0

        for member in members:
            display_name = member.get("display_name", "")
            score = name_similarity(candidate_name, display_name)
            if score > best_score and score >= threshold:
                best_score = score
                best_record = member

        return best_record
