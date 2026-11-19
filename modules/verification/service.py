"""Verification service enforcing cursive nicknames and member role transitions."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any

import discord

import config
from data.names import decursive, has_cursive

LOG = logging.getLogger("bot.verification.service")

BOLD_SCRIPT_CAPS = 0x1D4D0 - ord("A")
BOLD_SCRIPT_LOW = 0x1D4EA - ord("a")
NICKNAME_MAX_LENGTH = 32


class VerificationState(str, Enum):
    UNVERIFIED = "unverified"
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


VALID_TRANSITIONS: dict[VerificationState, set[VerificationState]] = {
    VerificationState.UNVERIFIED: {VerificationState.PENDING, VerificationState.VERIFIED},
    VerificationState.PENDING: {VerificationState.VERIFIED, VerificationState.REJECTED, VerificationState.UNVERIFIED},
    VerificationState.VERIFIED: {VerificationState.SUSPENDED, VerificationState.REVOKED},
    VerificationState.SUSPENDED: {VerificationState.VERIFIED, VerificationState.REVOKED},
    VerificationState.REJECTED: {VerificationState.PENDING, VerificationState.UNVERIFIED},
    VerificationState.REVOKED: {VerificationState.PENDING, VerificationState.UNVERIFIED},
}


def can_transition(current: VerificationState | str, target: VerificationState | str) -> bool:
    """Validate whether state transition is allowed."""
    try:
        cur_enum = VerificationState(current)
        tgt_enum = VerificationState(target)
        return tgt_enum in VALID_TRANSITIONS.get(cur_enum, set())
    except (ValueError, KeyError):
        return False


def to_cursive(text: str) -> str:
    """Transform Latin alphabet characters to Mathematical Bold Script."""
    result: list[str] = []
    for ch in text:
        code = ord(ch)
        if "A" <= ch <= "Z":
            result.append(chr(code + BOLD_SCRIPT_CAPS))
        elif "a" <= ch <= "z":
            result.append(chr(code + BOLD_SCRIPT_LOW))
        else:
            result.append(ch)
    return "".join(result)


def build_cursive_nickname(real_name: str, max_length: int = NICKNAME_MAX_LENGTH) -> str:
    """Format full real name into title-cased cursive text within Discord limits."""
    tokens = real_name.strip().split()
    if not tokens:
        return ""
    title_name = " ".join(t.capitalize() for t in tokens)
    cursive_text = to_cursive(title_name)
    if len(cursive_text) <= max_length:
        return cursive_text

    trimmed = cursive_text[:max_length]
    boundary = trimmed.rfind(" ")
    if boundary > 0:
        trimmed = trimmed[:boundary]
    return trimmed.strip()


def is_nickname_compliant(member: discord.Member) -> bool:
    """Check if member's nickname has valid cursive script."""
    nick = member.nick or ""
    return has_cursive(nick)


def is_member_verified(member: discord.Member, verif_record: dict[str, Any] | None = None) -> bool:
    """Check authoritative verification status (from DB record or verified role)."""
    if verif_record is not None:
        step = verif_record.get("verification_step")
        if step:
            return step == VerificationState.VERIFIED.value
        return bool(verif_record.get("is_verified", False))

    verified_role_name = getattr(config, "ROLE_VERIFIED", "「📗」Verified")
    return any(r.name == verified_role_name or r.id == getattr(config, "ROLE_VERIFIED_ID", None) for r in member.roles)


async def apply_verified_roles(member: discord.Member, gender: str | None = None) -> None:
    """Apply verified roles and remove temp restrictions upon verification."""
    if getattr(config, "VERIFICATION_AUDIT_ONLY_MODE", True):
        LOG.info("[AUDIT-ONLY] Suppressed role adjustments for member %s upon verification", member.id)
        return

    guild = member.guild
    temp_role = discord.utils.get(guild.roles, name=getattr(config, "ROLE_TEMP", "⛔ | None"))
    verified_role = discord.utils.get(guild.roles, name=getattr(config, "ROLE_VERIFIED", "「📗」Verified"))
    new_member_role = guild.get_role(getattr(config, "ROLE_NEW_MEMBER_ID", 1333538137091215380))

    male_role = guild.get_role(getattr(config, "ROLE_MALE_ID", 1333113498669940904))
    female_role = guild.get_role(getattr(config, "ROLE_FEMALE_ID", 1333113498669940903))
    gender_role = male_role if gender == "male" else (female_role if gender == "female" else None)
    opposite_role = female_role if gender == "male" else (male_role if gender == "female" else None)

    to_add = [r for r in (verified_role, new_member_role, gender_role) if r and r not in member.roles]
    to_remove = [r for r in (temp_role, opposite_role) if r and r in member.roles]

    if to_add:
        await member.add_roles(*to_add, reason="Verification completed: real name submitted")
    if to_remove:
        await member.remove_roles(*to_remove, reason="Verification completed: temp/opposite role removed")
