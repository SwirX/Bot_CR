"""Service for computing consolidated activity metrics across club domains."""

from __future__ import annotations

import logging
from typing import Any

LOG = logging.getLogger("bot.report.service")


async def generate_activity_report(
    bot: Any,
    month: int | None = None,
    year: int | None = None,
    unit: str = "IT Cell",
) -> dict[str, Any]:
    """Compile aggregated activity statistics from repositories."""
    users_repo = getattr(bot, "users_repo", None)
    tasks_repo = getattr(bot, "tasks_repo", None)
    meetings_repo = getattr(bot, "meetings_repo", None)
    tickets_repo = getattr(bot, "tickets_repo", None)
    audit_repo = getattr(bot, "audit_repo", None)

    # 1. Tasks metrics
    all_tasks = await tasks_repo.list_tasks(limit=100) if tasks_repo else []
    completed_tasks = [t for t in all_tasks if t.get("status") in ("completed", "done")]

    # 2. Tickets metrics
    open_tickets = await tickets_repo.list_tickets(status="open", limit=100) if tickets_repo else []
    closed_tickets = await tickets_repo.list_tickets(status="closed", limit=100) if tickets_repo else []

    # 3. Moderation & Audit events
    audit_events = await audit_repo.list_events(limit=100) if audit_repo else []

    return {
        "unit": unit,
        "month": month or "Current",
        "year": year or "Current",
        "total_tasks": len(all_tasks),
        "completed_tasks": len(completed_tasks),
        "task_completion_rate": f"{(len(completed_tasks) / max(1, len(all_tasks))) * 100:.1f}%",
        "open_tickets": len(open_tickets),
        "resolved_tickets": len(closed_tickets),
        "audit_events_count": len(audit_events),
    }
