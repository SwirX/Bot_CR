"""Repository for club support and inquiry tickets."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection


class TicketRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table = "tickets"

    async def get_ticket(self, ticket_id: str) -> dict[str, Any] | None:
        return await self._conn.get_row(self._table, ticket_id.strip())

    async def create_ticket(
        self,
        creator_user_id: str | int,
        channel_id: str | int,
        subject: str,
    ) -> dict[str, Any]:
        ticket_id = f"tkt_{uuid.uuid4().hex[:16]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "ticket_id": ticket_id,
            "channel_id": str(channel_id),
            "creator_user_id": str(creator_user_id),
            "subject": subject,
            "status": "open",
            "created_at": now_iso,
            "closed_at": None,
        }
        data = await self._conn.create_row(self._table, ticket_id, payload)
        self._cache.invalidate_tag("tickets")
        return data

    async def list_tickets(self, status: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        queries = [Query.limit(limit), Query.order_desc("created_at")]
        if status:
            queries.append(Query.equal("status", status))
        return await self._conn.list_rows(self._table, queries=queries)

    async def update_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        payload: dict[str, Any] = {"status": status}
        if status in ("closed", "resolved"):
            payload["closed_at"] = datetime.now(timezone.utc).isoformat()
        data = await self._conn.update_row(self._table, ticket_id.strip(), payload)
        self._cache.invalidate_tag("tickets")
        return data

    async def delete_ticket(self, ticket_id: str) -> bool:
        await self._conn.delete_row(self._table, ticket_id.strip())
        self._cache.invalidate_tag("tickets")
        return True
