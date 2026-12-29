"""Administrative verification routines and batch sweeps."""

from __future__ import annotations

import logging
from typing import Any

import discord

import config
from data.names import decursive, has_cursive
from modules.verification.reminders import evaluate_unverified_member
from modules.verification.service import build_cursive_nickname

LOG = logging.getLogger("bot.verification.admin")


async def run_namesweep(guild: discord.Guild, users_repo: Any, dry_run: bool = True) -> tuple[int, int]:
    """Scan guild members for cursive names and backfill records."""
    backfilled = 0
    unverified_count = 0
    for member in guild.members:
        if member.bot:
            continue
        nick = member.nick or ""
        if has_cursive(nick):
            if not dry_run and users_repo:
                plain_name = decursive(nick).strip()
                await users_repo.mark_verified(
                    user_id=member.id,
                    real_name=plain_name,
                    cursive_nickname=nick,
                )
                backfilled += 1
        else:
            unverified_count += 1
    return unverified_count, backfilled


async def run_set_name(
    member: discord.Member,
    name: str,
    users_repo: Any,
) -> tuple[bool, str]:
    """Assign a manually-typed real name and apply the cursive nickname.

    Staff counterpart to the self-service verification modal, for members who
    never ran it. The name is recorded first because the record is what
    ``/verify fix-nick`` and ``/member profile`` read; a failed nickname edit is
    therefore recoverable rather than data loss. Verification state is never
    touched, so this cannot grant verified status on its own.
    """
    given = name.strip()
    if not given:
        return False, "⚠️ The name can't be empty."

    nick = build_cursive_nickname(given)
    if not nick:
        return False, "⚠️ Couldn't build a cursive nickname from that name."

    saved = False
    if users_repo:
        try:
            await users_repo.set_real_name(member.id, given, nick)
            saved = True
        except Exception as exc:  # noqa: BLE001 - persistence must not block the rename
            LOG.warning("setname: could not persist real_name for %s: %s", member.id, exc)

    try:
        await member.edit(nick=nick, reason="setname: staff-assigned real name")
    except discord.Forbidden:
        detail = (
            f"**{given}** is saved — retry with `/verify fix-nick` once permissions allow."
            if saved else "the name wasn't saved either."
        )
        return False, (
            "⛔ I can't rename them: I need the *Manage Nicknames* permission "
            f"and a role above theirs. {detail}"
        )
    except discord.HTTPException as exc:
        if saved:
            return False, (
                f"⚠️ Nickname edit failed ({exc}), but **{given}** is saved — "
                "retry with `/verify fix-nick`."
            )
        return False, f"⚠️ Failed to set the nickname: {exc}"

    if not saved:
        return True, (
            f"✏️ Nickname is now `{nick}`, but **{given}** couldn't be written to "
            "the record — run this again once the store is reachable."
        )
    return True, f"✏️ Assigned **{given}** — nickname is now `{nick}`."


async def run_kick_unverified(
    guild: discord.Guild,
    bot: discord.Client,
    users_repo: Any,
    mod_repo: Any,
    audit_repo: Any,
    actor_id: str | int,
    dry_run: bool,
    confirm: bool,
) -> dict[str, int]:
    """Evaluate and optionally kick expired unverified members."""
    auto_kick = bool(not dry_run and confirm)
    results = {"prompted_level_1": 0, "prompted_level_2": 0, "kicked": 0, "deadline_expired_pending_kick": 0, "skipped": 0}

    for member in guild.members:
        outcome = await evaluate_unverified_member(
            member,
            users_repo,
            mod_repo,
            bot=bot,
            audit_repo=audit_repo,
            moderator_approved_kick=auto_kick,
            moderator_id=actor_id if auto_kick else None,
        )
        if outcome in results:
            results[outcome] += 1
        else:
            results["skipped"] += 1

    if audit_repo and auto_kick:
        await audit_repo.log_event(
            actor_id=actor_id,
            action="kick_unverified_batch",
            result="success",
            metadata={"kicked_count": results["kicked"]},
        )
    return results


async def run_normalize_all(guild: discord.Guild, users_repo: Any) -> tuple[int, int]:
    """Re-apply cursive nicknames to all verified members."""
    fixed = 0
    failed = 0
    for member in guild.members:
        if member.bot:
            continue
        verif = await users_repo.get_verification(member.id)
        if verif and verif.get("is_verified") and verif.get("real_name"):
            nick = member.nick or ""
            if not has_cursive(nick):
                curs = build_cursive_nickname(verif["real_name"])
                try:
                    await member.edit(nick=curs)
                    fixed += 1
                except discord.HTTPException:
                    failed += 1
    return fixed, failed


async def run_revoke_verification(
    member: discord.Member,
    users_repo: Any,
    audit_repo: Any,
    actor_id: str | int,
    reason: str,
) -> None:
    """Revoke verified status, reset roles, and log audit event."""
    if users_repo:
        await users_repo.set_verification_state(member.id, "revoked", reason=reason)

    temp_role = discord.utils.get(member.guild.roles, name=getattr(config, "ROLE_TEMP", "⛔ | None"))
    verified_role = discord.utils.get(member.guild.roles, name=getattr(config, "ROLE_VERIFIED", "「📗」Verified"))
    if verified_role and verified_role in member.roles:
        await member.remove_roles(verified_role, reason=reason)
    if temp_role and temp_role not in member.roles:
        await member.add_roles(temp_role, reason=reason)

    if audit_repo:
        await audit_repo.log_event(
            actor_id=actor_id,
            action="verification_revoked",
            target=member.id,
            metadata={"reason": reason},
        )
