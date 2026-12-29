"""Unit tests for the staff /mod setname path."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from discord.ext import commands

import config
from data.db.cache import MemoryCache
from data.db.repositories.users import UserRepository
from modules.mod.commands import ModerationCommands, _mod_group_gate, can_set_name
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


# ── /mod setname access gate ───────────────────────────────────────────

MODERATOR_ROLE_ID = 1587255246877622405


def _staff_member(*role_names, role_ids=(), bot=False, admin=False, uid=123456):
    member = MagicMock(spec=discord.Member)
    member.id = uid
    member.bot = bot
    member.guild = MagicMock()
    member.guild.owner_id = 1
    member.guild_permissions.administrator = admin
    roles = []
    for index, name in enumerate(role_names):
        role = MagicMock()
        role.name = name
        # ``_role_keys`` drops managed roles, and a bare MagicMock is truthy.
        role.managed = False
        role.id = role_ids[index] if index < len(role_ids) else 10_000 + index
        roles.append(role)
    member.roles = roles
    return member


def _ctx(author, manage_messages=False):
    ctx = MagicMock()
    ctx.author = author
    ctx.permissions = discord.Permissions(manage_messages=manage_messages)
    return ctx


def test_can_set_name_accepts_unit_heads():
    # "Head of Multimedia Unit" holds zero channel permissions in the live
    # server, so a permission-based gate would never reach it.
    head = _staff_member("「🎨」Head of Multimedia Unit")
    assert can_set_name(head) is True


# Verbatim from the live server (fetched2026-12-29), so a role renamed in
# Discord shows up here rather than as a head silently losing the command.
UNIT_HEAD_ROLES = (
    "「💻」Head of IT Unit",
    "「🎨」Head of Multimedia Unit",
    "「🗣️」Head of Communication & Docs Unit",
    "「🔧」Head of Technical Unit",
    "「🎎」Head of Organization Unit",
    "「🦾」Head of Project Unit",
)


@pytest.mark.parametrize("role_name", UNIT_HEAD_ROLES)
def test_every_unit_head_can_set_name(role_name):
    assert can_set_name(_staff_member(role_name)) is True


def test_can_set_name_accepts_the_moderator_role():
    moderator = _staff_member("Moderator", role_ids=(MODERATOR_ROLE_ID,))
    assert can_set_name(moderator) is True


def test_can_set_name_accepts_bot_administrators():
    admin = _staff_member("「✨」New Member", uid=407922956757499905)
    config.BOT_ADMIN_USER_IDS.add(admin.id)
    assert can_set_name(admin) is True


def test_can_set_name_rejects_everyone_else():
    assert can_set_name(_staff_member("「✨」New Member")) is False
    assert can_set_name(_staff_member("「💻」Member of IT Unit")) is False
    assert can_set_name(
        _staff_member("「🎨」Head of Multimedia Unit", bot=True)
    ) is False
    # A DM author is a User, not a Member, and has no roles to inspect.
    assert can_set_name(MagicMock(spec=discord.User)) is False


def test_group_gate_opens_setname_without_widening_everything():
    head = _staff_member("「🎎」Head of Organization Unit")
    assert _mod_group_gate(_ctx(head)) is True

    plain = _staff_member("「✨」New Member")
    with pytest.raises(commands.MissingPermissions):
        _mod_group_gate(_ctx(plain))
    # manage_messages still reaches the group on its own, as before.
    assert _mod_group_gate(_ctx(plain, manage_messages=True)) is True


def test_every_mod_subcommand_declares_its_own_gate():
    """The group gate is deliberately wider than manage_messages now, so no
    subcommand may lean on it — otherwise a head could warn or purge."""
    group = ModerationCommands.mod
    gates = {cmd.name: cmd.checks for cmd in group.commands}
    assert set(gates) == {
        "warn", "history", "clear", "purge", "timeout", "kick", "setname", "audit",
    }
    missing = [name for name, checks in gates.items() if not checks]
    assert missing == [], f"subcommands with no gate of their own: {missing}"
