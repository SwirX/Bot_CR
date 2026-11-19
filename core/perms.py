"""Centralized capability-based authorization and permission enforcement."""

from __future__ import annotations

import re
from enum import IntEnum
from typing import Any

import discord
from discord.ext import commands

import config


def _clean_role(name: str) -> str:
    """Strip emojis and non-alphanumeric symbols for resilient role matching."""
    return re.sub(r"[^\w\s]", "", name).strip().lower()


def _has_matching_role(member_role_names: set[str], allowed_roles: set[str | None]) -> bool:
    """Check role membership with case-insensitivity and emoji stripping."""
    clean_members = {_clean_role(r) for r in member_role_names if r}
    for target in allowed_roles:
        if not target:
            continue
        if target in member_role_names:
            return True
        clean_target = _clean_role(target)
        if clean_target and any(clean_target == cm or clean_target in cm or cm in clean_target for cm in clean_members):
            return True
    return False


class Capability(IntEnum):
    """Hierarchical authorization capabilities."""

    REGULAR = 0
    VERIFIED = 10
    IT_MEMBER = 20
    CELL_LEADER = 30
    ADMIN = 40
    SYSADMIN = 50


def resolve_user_capability(user: discord.User | discord.Member | None) -> Capability:
    """Determine highest capability for a user or member."""
    if user is None:
        return Capability.REGULAR

    # 1. System administrators (explicit user IDs or guild owner)
    sysadmin_ids = getattr(config, "BOT_ADMIN_USER_IDS", set())
    if user.id in sysadmin_ids:
        return Capability.SYSADMIN

    if not isinstance(user, discord.Member):
        return Capability.REGULAR

    if user.guild and user.guild.owner_id == user.id:
        return Capability.SYSADMIN

    # 2. Club and Bot Administration
    if getattr(getattr(user, "guild_permissions", None), "administrator", False):
        return Capability.ADMIN

    member_role_names = {r.name for r in getattr(user, "roles", []) if hasattr(r, "name")}
    admin_roles = {
        getattr(config, "ROLE_ARCHON", "Archon"),
        getattr(config, "ROLE_BOT_ADMIN", "Bot Admin"),
        getattr(config, "ROLE_PRESIDENT", "President"),
        getattr(config, "ROLE_VICE_PRESIDENT", "Vice President"),
    }
    if _has_matching_role(member_role_names, admin_roles):
        return Capability.ADMIN

    # 3. Cell Leaders / Managers
    leader_roles = set(getattr(config, "LEADER_ROLES", ["Lead", "Vice President", "President"]))
    leader_roles.update({"Lead", "President", "Vice President", "Manager", getattr(config, "ROLE_LEAD", "Lead"), getattr(config, "ROLE_MANAGER", "Manager")})
    if _has_matching_role(member_role_names, leader_roles):
        return Capability.CELL_LEADER

    # 4. IT Team Members & Developers
    it_roles = {
        getattr(config, "ROLE_BOT_DEVELOPER", "Bot Developer"),
        "IT Cell",
        "IT Team",
        "Developer",
    }
    if _has_matching_role(member_role_names, it_roles):
        return Capability.IT_MEMBER

    # 5. Verified Members
    verified_roles = {
        getattr(config, "ROLE_VERIFIED", "「📗」Verified"),
        getattr(config, "ROLE_MEMBER", "🌿 | LVL 01+"),
    }
    if _has_matching_role(member_role_names, verified_roles):
        return Capability.VERIFIED

    return Capability.REGULAR


def has_capability(user: discord.User | discord.Member | None, required: Capability) -> bool:
    """Return True if user possesses at least the required capability level."""
    return resolve_user_capability(user) >= required


def can_control_minecraft(user: discord.User | discord.Member | None) -> bool:
    """Minecraft control requires explicit MC user ID or Archon/Guild Owner."""
    if user is None:
        return False
    mc_user_ids = getattr(config, "MC_CONTROL_USER_IDS", getattr(config, "BOT_ADMIN_USER_IDS", set()))
    if user.id in mc_user_ids:
        return True
    if isinstance(user, discord.Member):
        if user.guild and user.guild.owner_id == user.id:
            return True
        archon = getattr(config, "ROLE_ARCHON", "Archon")
        if any(r.name == archon for r in user.roles):
            return True
    return False


def is_bot_admin(user: discord.User | discord.Member | None) -> bool:
    """Backward-compatible admin check."""
    return has_capability(user, Capability.ADMIN)


def require_capability(required: Capability):
    """Command check for hybrid and prefix commands."""
    async def predicate(ctx: commands.Context) -> bool:
        if not has_capability(ctx.author, required):
            raise commands.MissingPermissions([f"Capability: {required.name}"])
        return True

    return commands.check(predicate)


def require_admin():
    return require_capability(Capability.ADMIN)


def require_sysadmin():
    return require_capability(Capability.SYSADMIN)


def require_cell_leader():
    return require_capability(Capability.CELL_LEADER)


def require_it_member():
    return require_capability(Capability.IT_MEMBER)


def require_verified():
    return require_capability(Capability.VERIFIED)


def require_minecraft_admin():
    """Command check restricted explicitly to designated Minecraft administrators."""
    async def predicate(ctx: commands.Context) -> bool:
        if not can_control_minecraft(ctx.author):
            raise commands.MissingPermissions(["Minecraft Administrator"])
        return True

    return commands.check(predicate)
