"""Repository for tracked club tasks."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from appwrite.query import Query

from data.db.cache import MemoryCache
from data.db.connection import DatabaseConnection, db_connection

VALID_STATUSES = {"todo", "in_progress", "review", "completed", "blocked", "cancelled"}


class TaskRepository:
    def __init__(self, connection: DatabaseConnection | None = None, cache: MemoryCache | None = None) -> None:
        self._conn = connection or db_connection
        self._cache = cache or MemoryCache()
        self._table = "tasks"

    async def get_task(self, task_id: str) -> dict[str, Any] | None:
        tid = task_id.strip()
        cache_key = f"task:{tid}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._conn.get_row(self._table, tid)
        if data:
            self._cache.set(cache_key, data, ttl_seconds=60.0, tags={"tasks"})
        return data

    async def create_task(
        self,
        title: str,
        creator_user_id: str | int,
        description: str = "",
        assignee_user_id: str | int | None = None,
        priority: str = "medium",
        due_at_iso: str | None = None,
    ) -> dict[str, Any]:
        task_id = f"tsk_{uuid.uuid4().hex[:16]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "task_id": task_id,
            "title": title,
            "description": description,
            "creator_user_id": str(creator_user_id),
            "assignee_user_id": str(assignee_user_id) if assignee_user_id else None,
            "status": "todo",
            "priority": priority,
            "due_at": due_at_iso,
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        data = await self._conn.create_row(self._table, task_id, payload)
        self._cache.invalidate_tag("tasks")
        return data

    async def list_tasks(
        self,
        status: str | None = None,
        assignee_user_id: str | int | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        queries = [Query.limit(limit), Query.order_desc("created_at")]
        if status:
            queries.append(Query.equal("status", status))
        if assignee_user_id:
            queries.append(Query.equal("assignee_user_id", str(assignee_user_id)))

        return await self._conn.list_rows(self._table, queries=queries)

    async def update_task(self, task_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        tid = task_id.strip()
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {**updates, "updated_at": now_iso}
        data = await self._conn.update_row(self._table, tid, payload)
        self._cache.invalidate_tag("tasks")
        return data

    async def update_status(self, task_id: str, status: str) -> dict[str, Any]:
        normalized = "completed" if status == "done" else status
        return await self.update_task(task_id, {"status": normalized})

    async def block_task(self, task_id: str, reason: str) -> dict[str, Any]:
        task = await self.get_task(task_id)
        desc = task.get("description", "") if task else ""
        block_note = f"\n[BLOCKED: {reason}]"
        new_desc = (desc + block_note).strip()
        return await self.update_task(task_id, {"status": "blocked", "description": new_desc})

    async def complete_task(self, task_id: str, resolution: str = "") -> dict[str, Any]:
        task = await self.get_task(task_id)
        desc = task.get("description", "") if task else ""
        if resolution:
            desc = (desc + f"\n[COMPLETED: {resolution}]").strip()
        return await self.update_task(task_id, {"status": "completed", "description": desc})

    async def list_overdue_tasks(self, limit: int = 50) -> list[dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat()
        all_active = await self.list_tasks(limit=limit)
        overdue = []
        for t in all_active:
            if t.get("status") in ("completed", "cancelled", "done"):
                continue
            due = t.get("due_at")
            if due and due < now_iso:
                overdue.append(t)
        return overdue

    async def delete_task(self, task_id: str) -> bool:
        await self._conn.delete_row(self._table, task_id.strip())
        self._cache.invalidate_tag("tasks")
        return True
