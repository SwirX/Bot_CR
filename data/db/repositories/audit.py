"""Structured audit log repository capturing sensitive system and moderation actions."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection

LOG = logging.getLogger("bot.db.audit")

_REDACTED_KEYS = {"token", "key", "secret", "password", "auth", "authorization", "api_key"}


def _sanitize_metadata(meta: dict[str, Any] | None) -> dict[str, Any]:
    """Sanitize metadata to ensure no sensitive credentials or tokens are ever logged."""
    if not meta:
        return {}
    clean: dict[str, Any] = {}
    for k, v in meta.items():
        if any(bad in k.lower() for bad in _REDACTED_KEYS):
            clean[k] = "[REDACTED]"
        elif isinstance(v, dict):
            clean[k] = _sanitize_metadata(v)
        else:
            clean[k] = v
    return clean


class AuditRepository:
    """Manages structured audit records in the moderation_actions table."""

    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table = "moderation_actions"

    async def log_event(
        self,
        actor_id: str | int,
        action: str,
        target: str | int = "",
        result: str = "success",
        metadata: dict[str, Any] | None = None,
        failure_reason: str | None = None,
    ) -> dict[str, Any]:
        """Record a structured audit log event."""
        action_id = f"aud_{uuid.uuid4().hex[:16]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        clean_meta = _sanitize_metadata(metadata)

        payload_meta = {
            "result": result,
            "metadata": clean_meta,
        }
        if failure_reason:
            payload_meta["failure_reason"] = failure_reason

        reason_str = json.dumps(payload_meta, separators=(",", ":"))
        # Truncate reason string if it exceeds Appwrite column length (500 chars)
        if len(reason_str) > 500:
            payload_meta["metadata"] = {"truncated": True}
            reason_str = json.dumps(payload_meta, separators=(",", ":"))[:500]

        action_type = f"audit:{action}" if not action.startswith("audit:") else action
        target_str = str(target) if target else str(actor_id)

        payload = {
            "action_id": action_id,
            "target_user_id": target_str[:36],
            "moderator_user_id": str(actor_id)[:36],
            "action_type": action_type[:30],
            "reason": reason_str,
            "created_at": now_iso,
            "expires_at": None,
            "is_active": True,
        }

        try:
            data = await self._conn.create_row(self._table, action_id, payload)
            self._cache.invalidate_tag("audit_logs")
            return data
        except Exception as exc:
            LOG.error("Failed to record audit event %s: %s", action, exc)
            return payload

    async def list_events(
        self,
        action: str | None = None,
        actor_id: str | int | None = None,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        """Retrieve recent audit events, optionally filtered."""
        queries = [Query.order_desc("created_at"), Query.limit(min(max(1, limit), 100))]
        if action:
            act_type = f"audit:{action}" if not action.startswith("audit:") else action
            queries.append(Query.equal("action_type", act_type[:30]))
        if actor_id:
            queries.append(Query.equal("moderator_user_id", str(actor_id)))

        try:
            return await self._conn.list_rows(self._table, queries=queries)
        except Exception as exc:
            LOG.error("Failed to fetch audit events: %s", exc)
            return []
