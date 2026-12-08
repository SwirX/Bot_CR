"""High-performance TTL cache with selective tag-based invalidation."""

from __future__ import annotations

import time
from typing import Any, Callable, Coroutine


class CacheItem:
    __slots__ = ("value", "expires_at", "tags")

    def __init__(self, value: Any, ttl_seconds: float, tags: set[str] | None = None) -> None:
        self.value = value
        self.expires_at = time.monotonic() + ttl_seconds
        self.tags = tags or set()

    @property
    def is_expired(self) -> bool:
        return time.monotonic() >= self.expires_at


class MemoryCache:
    """In-memory key-value cache supporting TTL and selective tag purging."""

    def __init__(self, max_entries: int = 5000) -> None:
        self._entries: dict[str, CacheItem] = {}
        self._max_entries = max_entries

    def get(self, key: str, default: Any = None) -> Any:
        item = self._entries.get(key)
        if item is None:
            return default
        if item.is_expired:
            self._entries.pop(key, None)
            return default
        return item.value

    def set(self, key: str, value: Any, ttl_seconds: float = 60.0, tags: set[str] | None = None) -> None:
        if len(self._entries) >= self._max_entries:
            self._evict_expired_or_oldest()
        self._entries[key] = CacheItem(value, ttl_seconds, tags)

    def delete(self, key: str) -> None:
        self._entries.pop(key, None)

    def invalidate_tag(self, tag: str) -> int:
        keys_to_purge = [k for k, item in self._entries.items() if tag in item.tags]
        for key in keys_to_purge:
            self._entries.pop(key, None)
        return len(keys_to_purge)

    def clear(self) -> None:
        self._entries.clear()

    async def get_or_set(
        self,
        key: str,
        producer: Callable[[], Coroutine[Any, Any, Any]],
        ttl_seconds: float = 60.0,
        tags: set[str] | None = None,
    ) -> Any:
        cached = self.get(key)
        if cached is not None:
            return cached
        computed = await producer()
        self.set(key, computed, ttl_seconds=ttl_seconds, tags=tags)
        return computed

    def _evict_expired_or_oldest(self) -> None:
        now = time.monotonic()
        expired = [k for k, item in self._entries.items() if item.expires_at <= now]
        if expired:
            for k in expired:
                self._entries.pop(k, None)
            return
        # If nothing is expired, evict 10 percent of keys to maintain throughput budget
        purge_count = max(1, len(self._entries) // 10)
        for key in list(self._entries.keys())[:purge_count]:
            self._entries.pop(key, None)
