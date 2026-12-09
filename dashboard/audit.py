"""Persistent audit log for dashboard actions.

Events are appended to a JSONL file so the history survives restarts and
sessions. ``recent`` reads the tail of the file, newest first.
"""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

_MAX_READ = 500

_LOCK = threading.Lock()
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LOG_PATH = os.path.join(_BASE_DIR, "data", "dashboard_audit.jsonl")


def _path() -> str:
    return os.environ.get("DASHBOARD_AUDIT_LOG", _LOG_PATH)


def log(action: str, actor: dict[str, Any] | None, details: dict[str, Any] | None = None) -> None:
    entry = {
        "ts": time.time(),
        "action": action,
        "actor": {
            "id": (actor or {}).get("id"),
            "username": (actor or {}).get("username") or (actor or {}).get("global_name"),
        },
        "details": details or {},
    }
    path = _path()
    try:
        with _LOCK:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    except OSError:
        # Never let audit failures break an action.
        pass


def _tail_lines(path: str, max_lines: int) -> list[str]:
    """Read the last ``max_lines`` lines without loading the whole file."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            block = 64 * 1024
            data = b""
            while size > 0 and data.count(b"\n") <= max_lines:
                step = min(block, size)
                size -= step
                fh.seek(size)
                data = fh.read(step) + data
            lines = data.decode("utf-8", errors="replace").splitlines()
            return lines[-max_lines:]
    except OSError:
        return []


def recent(limit: int = 100) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), _MAX_READ))
    out: list[dict[str, Any]] = []
    for line in reversed(_tail_lines(_path(), limit)):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out
