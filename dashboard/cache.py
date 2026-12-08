"""Simple TTL caches for dashboard reads (in-memory, bounded by key use)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Awaitable


@dataclass
class Entry:
    value: Any
    expires_at: float


class TTLCache:
    def __init__(self, ttl_seconds: int = 60):
        self.ttl = max(1, int(ttl_seconds))
        self._data: dict[str, Entry] = {}

    def get(self, key: str) -> Any | None:
        entry = self._data.get(key)
        if not entry:
            return None
        if entry.expires_at < time.time():
            self._data.pop(key, None)
            return None
        return entry.value

    def set(self, key: str, value: Any, ttl: int | None = None) -> Any:
        seconds = self.ttl if ttl is None else max(1, int(ttl))
        self._data[key] = Entry(value=value, expires_at=time.time() + seconds)
        return value

    def delete(self, key: str) -> None:
        self._data.pop(key, None)

    def clear(self) -> None:
        self._data.clear()

    async def get_or_set(self, key: str, factory: Callable[[], Awaitable[Any]], ttl: int | None = None) -> Any:
        cached = self.get(key)
        if cached is not None:
            return cached
        value = await factory()
        self.set(key, value, ttl=ttl)
        return value
