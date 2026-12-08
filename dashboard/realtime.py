"""Gateway-driven realtime state and fan-out for the dashboard.

Discord pushes events to the bot over its gateway connection. We keep an
in-memory message cache updated from those events and fan them out to browser
clients over SSE, so the UI updates without polling the REST API.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

MAX_MESSAGES_PER_CHANNEL = 1500


class MessageCache:
    """Per-channel message store that keeps deleted messages (marked)."""

    def __init__(self, limit: int = MAX_MESSAGES_PER_CHANNEL) -> None:
        self.limit = limit
        self._channels: dict[str, dict[str, dict]] = {}

    def _store(self, channel_id: str) -> dict[str, dict]:
        return self._channels.setdefault(str(channel_id), {})

    def has(self, channel_id: str | int) -> bool:
        return bool(self._channels.get(str(channel_id)))

    def list(self, channel_id: str | int) -> list[dict]:
        store = self._channels.get(str(channel_id)) or {}
        return sorted(store.values(), key=lambda m: int(m["id"]))

    def get(self, channel_id: str | int, message_id: str | int) -> dict | None:
        return (self._channels.get(str(channel_id)) or {}).get(str(message_id))

    def seed(self, channel_id: str | int, messages: list[dict]) -> None:
        store = self._store(str(channel_id))
        for m in messages:
            mid = str(m["id"])
            existing = store.get(mid) or {}
            merged = {**existing, **m}
            if existing.get("deleted") and not m.get("deleted"):
                merged["deleted"] = False
                merged.pop("deleted_at", None)
            store[mid] = merged
        self._trim(str(channel_id))

    def upsert(self, channel_id: str | int, message: dict) -> dict:
        store = self._store(str(channel_id))
        mid = str(message["id"])
        existing = store.get(mid) or {}
        merged = {**existing, **message}
        if existing.get("deleted") and not message.get("deleted"):
            merged["deleted"] = False
            merged.pop("deleted_at", None)
        store[mid] = merged
        self._trim(str(channel_id))
        return merged

    def mark_deleted(self, channel_id: str | int, message_id: str | int) -> dict | None:
        store = self._store(str(channel_id))
        msg = store.get(str(message_id))
        if msg is None:
            return None
        if not msg.get("deleted"):
            msg["deleted"] = True
            msg["deleted_at"] = time.time()
        return msg

    def reconcile(self, channel_id: str | int, server_messages: list[dict]) -> None:
        """Mark cached messages in the fetched window that no longer exist."""
        if not server_messages:
            return
        store = self._store(str(channel_id))
        ids = {str(m["id"]) for m in server_messages}
        cutoff = min(int(m["id"]) for m in server_messages)
        for mid, msg in store.items():
            try:
                mid_int = int(mid)
            except (TypeError, ValueError):
                continue
            if mid_int >= cutoff and mid not in ids and not msg.get("deleted"):
                msg["deleted"] = True
                msg["deleted_at"] = time.time()
        for m in server_messages:
            self.upsert(str(channel_id), m)

    def drop_channel(self, channel_id: str | int) -> None:
        self._channels.pop(str(channel_id), None)

    def _trim(self, channel_id: str) -> None:
        store = self._channels.get(channel_id) or {}
        if len(store) <= self.limit:
            return
        ids = sorted(store, key=lambda x: int(x))
        for mid in ids[: len(store) - self.limit]:
            store.pop(mid, None)


MESSAGE_CACHE = MessageCache()

_subscribers: set[asyncio.Queue] = set()


def subscribe() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    _subscribers.add(q)
    return q


def unsubscribe(q: asyncio.Queue) -> None:
    _subscribers.discard(q)


def publish(event: dict[str, Any]) -> None:
    for q in list(_subscribers):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass
