"""Repository for meetings and attendee join/leave records."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection


class MeetingRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table_meetings = "meetings"
        self._table_attendees = "meeting_attendees"

    async def create_meeting(
        self,
        channel_id: str | int,
        channel_name: str,
        host_user_id: str | int,
        topic: str,
        permission_snapshot: str = "",
    ) -> dict[str, Any]:
        meeting_id = f"mtg_{uuid.uuid4().hex[:16]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "meeting_id": meeting_id,
            "channel_id": str(channel_id),
            "channel_name": channel_name,
            "host_user_id": str(host_user_id),
            "topic": topic,
            "status": "active",
            "started_at": now_iso,
            "permission_snapshot": permission_snapshot,
        }
        data = await self._conn.create_row(self._table_meetings, meeting_id, payload)
        self._cache.invalidate_tag("meetings")
        return data

    async def get_active_meeting(self, channel_id: str | int) -> dict[str, Any] | None:
        cid = str(channel_id)
        queries = [Query.equal("channel_id", cid), Query.equal("status", "active"), Query.limit(1)]
        rows = await self._conn.list_rows(self._table_meetings, queries=queries)
        if not rows:
            return None
        return rows[0]

    async def end_meeting(self, meeting_id: str) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {"status": "ended", "ended_at": now_iso}
        data = await self._conn.update_row(self._table_meetings, meeting_id, payload)
        self._cache.invalidate_tag("meetings")
        return data

    async def record_attendee_join(self, meeting_id: str, user_id: str | int) -> str:
        att_id = f"att_{uuid.uuid4().hex[:16]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "attendance_id": att_id,
            "meeting_id": meeting_id,
            "user_id": str(user_id),
            "joined_at": now_iso,
            "duration_seconds": 0,
        }
        await self._conn.create_row(self._table_attendees, att_id, payload)
        return att_id

    async def record_attendee_leave(self, attendance_id: str, joined_at_iso: str) -> None:
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        try:
            started = datetime.fromisoformat(joined_at_iso)
            duration = max(0, int((now - started).total_seconds()))
        except Exception:
            duration = 0

        payload = {"left_at": now_iso, "duration_seconds": duration}
        await self._conn.update_row(self._table_attendees, attendance_id, payload)
