"""In-memory audit log for dashboard actions."""

from __future__ import annotations

import collections
import time
from typing import Any

_MAX = 500
_events: collections.deque[dict[str, Any]] = collections.deque(maxlen=_MAX)


def log(action: str, actor: dict[str, Any] | None, details: dict[str, Any] | None = None) -> None:
    _events.appendleft(
        {
            "ts": time.time(),
            "action": action,
            "actor": {
                "id": (actor or {}).get("id"),
                "username": (actor or {}).get("username") or (actor or {}).get("global_name"),
            },
            "details": details or {},
        }
    )


def recent(limit: int = 100) -> list[dict[str, Any]]:
    return list(list(_events)[: max(1, min(limit, _MAX))])
