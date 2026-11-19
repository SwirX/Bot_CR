"""Unit tests for capability-based authorization and permissions."""

from unittest.mock import MagicMock
import pytest
import discord
from core.perms import (
    Capability,
    can_control_minecraft,
    has_capability,
    resolve_user_capability,
)
import config


def test_sysadmin_explicit_id():
    user = MagicMock(spec=discord.User)
    user.id = 407922956757499905
    config.BOT_ADMIN_USER_IDS.add(user.id)

    cap = resolve_user_capability(user)
    assert cap == Capability.SYSADMIN
    assert has_capability(user, Capability.ADMIN)
    assert has_capability(user, Capability.CELL_LEADER)
    assert has_capability(user, Capability.IT_MEMBER)
    assert has_capability(user, Capability.VERIFIED)


def test_regular_member_without_roles():
    member = MagicMock(spec=discord.Member)
    member.id = 999999
    member.guild = MagicMock()
    member.guild.owner_id = 111111
    member.guild_permissions.administrator = False
    member.roles = []

    cap = resolve_user_capability(member)
    assert cap == Capability.REGULAR
    assert not has_capability(member, Capability.VERIFIED)
    assert not has_capability(member, Capability.ADMIN)


def test_cell_leader_capability():
    member = MagicMock(spec=discord.Member)
    member.id = 888888
    member.guild = MagicMock()
    member.guild.owner_id = 111111
    member.guild_permissions.administrator = False

    role_lead = MagicMock()
    role_lead.name = "Lead"
    member.roles = [role_lead]

    cap = resolve_user_capability(member)
    assert cap >= Capability.CELL_LEADER
    assert has_capability(member, Capability.CELL_LEADER)
    assert not has_capability(member, Capability.ADMIN)


def test_minecraft_control_permission():
    allowed_user = MagicMock(spec=discord.User)
    allowed_user.id = 555555
    config.MC_CONTROL_USER_IDS.add(allowed_user.id)
    assert can_control_minecraft(allowed_user) is True

    disallowed_user = MagicMock(spec=discord.Member)
    disallowed_user.id = 666666
    disallowed_user.guild = MagicMock()
    disallowed_user.guild.owner_id = 111111
    disallowed_user.roles = []
    assert can_control_minecraft(disallowed_user) is False
