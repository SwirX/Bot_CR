"""Unit tests for Audit, Task, Event, and Ticket repositories with mocks."""

import asyncio
from unittest.mock import AsyncMock, MagicMock
from data.db.repositories.audit import AuditRepository, _sanitize_metadata
from data.db.repositories.tasks import TaskRepository
from data.db.repositories.events import EventRepository
from data.db.repositories.tickets import TicketRepository


def test_audit_sanitization():
    meta = {
        "user": "alice",
        "api_key": "secret_abc123",
        "nested": {"token": "top_secret_xyz", "count": 42},
    }
    clean = _sanitize_metadata(meta)
    assert clean["user"] == "alice"
    assert clean["api_key"] == "[REDACTED]"
    assert clean["nested"]["token"] == "[REDACTED]"
    assert clean["nested"]["count"] == 42


def test_audit_repository():
    mock_conn = MagicMock()
    mock_conn.create_row = AsyncMock(return_value={"status": "ok"})
    mock_conn.list_rows = AsyncMock(return_value=[{"action_type": "audit:test"}])

    audit = AuditRepository(connection=mock_conn)

    async def _run():
        res = await audit.log_event(actor_id=123, action="test_action", target=456, metadata={"foo": "bar"})
        assert res is not None
        mock_conn.create_row.assert_called_once()

        events = await audit.list_events(limit=5)
        assert len(events) == 1

    asyncio.run(_run())


def test_task_repository_blocking_and_completion():
    mock_conn = MagicMock()
    mock_conn.get_row = AsyncMock(return_value={"task_id": "tsk_1", "description": "Original", "status": "todo"})
    mock_conn.update_row = AsyncMock(return_value={"status": "updated"})

    tasks = TaskRepository(connection=mock_conn)

    async def _run():
        await tasks.block_task("tsk_1", "Waiting on parts")
        mock_conn.update_row.assert_called_once()
        args = mock_conn.update_row.call_args[0]
        payload = args[2]
        assert payload["status"] == "blocked"
        assert "[BLOCKED: Waiting on parts]" in payload["description"]

        await tasks.complete_task("tsk_1", "Parts arrived and assembled")
        args2 = mock_conn.update_row.call_args[0]
        payload2 = args2[2]
        assert payload2["status"] == "completed"

    asyncio.run(_run())


def test_event_repository():
    mock_conn = MagicMock()
    mock_conn.create_row = AsyncMock(return_value={"item_id": "evt_1"})
    events = EventRepository(connection=mock_conn)

    async def _run():
        res = await events.create_event(
            title="RoboHack 2026",
            organizer_user_id=12345,
            starts_at_iso="2026-12-01T10:00:00Z",
            item_type="hackathon",
        )
        assert res["item_id"] == "evt_1"
        mock_conn.create_row.assert_called_once()

    asyncio.run(_run())


def test_ticket_repository():
    mock_conn = MagicMock()
    mock_conn.create_row = AsyncMock(return_value={"ticket_id": "tkt_1", "status": "open"})
    mock_conn.update_row = AsyncMock(return_value={"status": "closed"})
    tickets = TicketRepository(connection=mock_conn)

    async def _run():
        created = await tickets.create_ticket(12345, 99999, "Need 3D Printer filament")
        assert created["ticket_id"] == "tkt_1"

        await tickets.update_status("tkt_1", "closed")
        mock_conn.update_row.assert_called_once()
        args = mock_conn.update_row.call_args[0]
        assert args[2]["status"] == "closed"
        assert args[2]["closed_at"] is not None

    asyncio.run(_run())
