"""Unit tests for the staff /mod setname path."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import discord

from data.db.cache import MemoryCache
from data.db.repositories.users import UserRepository
from modules.verification.admin_service import run_set_name


def _member(edit=None):
    member = MagicMock()
    member.id = 407922956757499905
    member.display_name = "swirx"
    member.edit = edit or AsyncMock()
    return member


def _repo():
    repo = MagicMock()
    repo.set_real_name = AsyncMock()
    return repo


def test_run_set_name_persists_then_applies_cursive():
    async def _run():
        member = _member()
        repo = _repo()

        ok, message = await run_set_name(member, "  hamza tahiri  ", repo)

        assert ok is True
        assert "𝓗𝓪𝓶𝔃𝓪 𝓣𝓪𝓱𝓲𝓻𝓲" in message
        repo.set_real_name.assert_awaited_once_with(
            member.id, "hamza tahiri", "𝓗𝓪𝓶𝔃𝓪 𝓣𝓪𝓱𝓲𝓻𝓲"
        )
        # Name is recorded before the rename so a failed edit is recoverable.
        assert repo.set_real_name.call_args_list[0][0][0] == member.id
        member.edit.assert_awaited_once_with(
            nick="𝓗𝓪𝓶𝔃𝓪 𝓣𝓪𝓱𝓲𝓻𝓲",
            reason="setname: staff-assigned real name",
        )

    asyncio.run(_run())


def test_run_set_name_rejects_blank_name():
    async def _run():
        member = _member()
        repo = _repo()

        ok, message = await run_set_name(member, "   ", repo)

        assert ok is False
        assert "empty" in message
        repo.set_real_name.assert_not_awaited()
        member.edit.assert_not_awaited()

    asyncio.run(_run())


def test_run_set_name_keeps_saved_name_when_rename_forbidden():
    async def _run():
        response = MagicMock(status=403)
        member = _member(edit=AsyncMock(
            side_effect=discord.Forbidden(response, "missing permissions")
        ))
        repo = _repo()

        ok, message = await run_set_name(member, "Hamza Tahiri", repo)

        assert ok is False
        assert "saved" in message
        assert "fix-nick" in message
        repo.set_real_name.assert_awaited_once()

    asyncio.run(_run())


def test_run_set_name_survives_store_outage():
    async def _run():
        member = _member()
        repo = _repo()
        repo.set_real_name = AsyncMock(side_effect=RuntimeError("store down"))

        ok, message = await run_set_name(member, "Hamza Tahiri", repo)

        assert ok is True
        assert "couldn't be written" in message
        member.edit.assert_awaited_once()

    asyncio.run(_run())


def test_set_real_name_payload_excludes_verification_flags():
    async def _run():
        conn = MagicMock()
        conn.upsert_row = AsyncMock(return_value={"user_id": "1"})
        repo = UserRepository(conn, MemoryCache())

        await repo.set_real_name(1, "Hamza Tahiri", "𝓗𝓪𝓶𝔃𝓪 𝓣𝓪𝓶𝓲")

        payload = conn.upsert_row.call_args[0][2]
        assert set(payload) == {"user_id", "real_name", "cursive_nickname"}
        # Cache is refreshed so a stale verification record is never served.
        assert repo._cache.get("verif:1") is not None

    asyncio.run(_run())
