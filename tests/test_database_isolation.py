"""Tests verifying strict runtime database isolation for club_os."""

import pytest
from data.db.connection import DatabaseConnection
from data.db.repositories.club_os_reader import ClubOsReader


def test_club_os_runtime_mutation_guard():
    conn = DatabaseConnection()

    # create_row targeting club_os must raise PermissionError
    with pytest.raises(PermissionError) as exc_create:
        import asyncio
        asyncio.run(conn.create_row("members", "row123", {"name": "Hacker"}, database_id="club_os"))
    assert "CRITICAL SECURITY VIOLATION" in str(exc_create.value)

    # update_row targeting club_os must raise PermissionError
    with pytest.raises(PermissionError) as exc_update:
        asyncio.run(conn.update_row("members", "row123", {"name": "Hacker"}, database_id="club_os"))
    assert "CRITICAL SECURITY VIOLATION" in str(exc_update.value)

    # upsert_row targeting club_os must raise PermissionError
    with pytest.raises(PermissionError) as exc_upsert:
        asyncio.run(conn.upsert_row("members", "row123", {"name": "Hacker"}, database_id="club_os"))
    assert "CRITICAL SECURITY VIOLATION" in str(exc_upsert.value)

    # delete_row targeting club_os must raise PermissionError
    with pytest.raises(PermissionError) as exc_delete:
        asyncio.run(conn.delete_row("members", "row123", database_id="club_os"))
    assert "CRITICAL SECURITY VIOLATION" in str(exc_delete.value)


def test_club_os_reader_has_strictly_readonly_interface():
    reader = ClubOsReader()
    forbidden = ["create", "update", "delete", "upsert", "set", "write", "post", "put", "patch"]
    methods = [m for m in dir(reader) if not m.startswith("_")]
    for f in forbidden:
        assert not any(f in m.lower() for m in methods), f"Forbidden write method detected: {f}"
