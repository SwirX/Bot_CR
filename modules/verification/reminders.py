"""Progressive verification reminders and kick-threat escalation engine."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import discord

import config
from data.names import has_cursive
from modules.verification.views import StartVerificationView

LOG = logging.getLogger("bot.verification.reminders")

REMINDER_LEVEL_1_TEXT = (
    "Salam! We noticed that you haven't completed your club verification yet.\n"
    "Please click the button below to submit your real full name.\n"
    "You will receive your custom cursive server nickname and full access to the club channels.\n\n"
    "سلام! شفنا بلي باقي ما كملتيش التحقق بالاسم الحقيقي ديالك.\n"
    "كليكي على الزر التحت باش تدخل معلوماتك وتاخد الاسم ديالك بالخط cursive."
)

REMINDER_LEVEL_2_THREAT = (
    "⚠️ **FINAL WARNING / INZAR NIHA2I: VERIFICATION REQUIRED** ⚠️\n\n"
    "You have NOT completed your verification with your real name, and you do not have a verified cursive nickname.\n"
    "Under server regulations, unverified members will be **KICKED FROM THE SERVER IN 24 HOURS**.\n\n"
    "Click the button below to verify immediately to retain your membership.\n\n"
    "⚠️ **تحذير نهائي**: ما زال ما كملتيش التحقق من الهوية ديالك بالاسم الحقيقي.\n"
    "الأعضاء غير المؤكدين غادي يتم الطرد ديالهم من السيرفر بعد 24 ساعة إذا لم تكمل التحقق."
)


async def send_verification_prompt(member: discord.Member, bot: discord.Client, warning_level: int = 1) -> bool:
    """Send progressive DM prompt or kick threat to an unverified member."""
    if getattr(config, "VERIFICATION_AUDIT_ONLY_MODE", True):
        LOG.info("[AUDIT-ONLY] Suppressed verification DM prompt to member %s (warning_level=%d)", member.id, warning_level)
        return False

    text = REMINDER_LEVEL_2_THREAT if warning_level >= 2 else REMINDER_LEVEL_1_TEXT
    view = StartVerificationView(bot)

    try:
        await member.send(content=text, view=view)
        return True
    except discord.Forbidden:
        LOG.info("Cannot DM member %s (DMs closed)", member.id)
        return False
    except Exception as exc:
        LOG.warning("Failed to DM reminder to %s: %s", member.id, exc)
        return False


async def evaluate_unverified_member(
    member: discord.Member,
    users_repo: Any,
    mod_repo: Any = None,
    bot: Any = None,
    audit_repo: Any = None,
    moderator_approved_kick: bool = False,
    moderator_id: str | int | None = None,
    grace_hours: int = 24,
) -> str:
    """Evaluate member verification status and escalate reminders. Automatic kicking is strictly disabled;

    moderator authorization is required.
    """
    if member.bot:
        return "bot_skipped"

    if getattr(config, "VERIFICATION_AUDIT_ONLY_MODE", True):
        LOG.info("[AUDIT-ONLY] Evaluated member %s in audit-only mode; kick and reminder actions suppressed", member.id)
        return "audit_only_evaluated"

    nick = member.nick or ""
    if has_cursive(nick):
        return "already_cursive"

    verif = await users_repo.get_verification(member.id) if users_repo else None
    if verif and verif.get("is_verified"):
        return "already_verified"

    reminder_count = int(verif.get("reminder_count", 0)) if verif else 0
    threat_deadline_raw = verif.get("threat_deadline") if verif else None

    now = datetime.now(timezone.utc)

    # Check if threat deadline expired
    if threat_deadline_raw:
        try:
            deadline = datetime.fromisoformat(threat_deadline_raw)
            if now >= deadline:
                # Automatic kicking is prohibited. Only execute if explicitly approved by an authorized moderator.
                if moderator_approved_kick and moderator_id:
                    try:
                        await member.kick(reason="Moderator-approved eviction: failed to complete verification before threat deadline")
                        if mod_repo:
                            await mod_repo.log_action(
                                target_user_id=member.id,
                                moderator_user_id=moderator_id,
                                action_type="kick",
                                reason="Unverified eviction: missed cursive verification deadline (moderator approved)",
                            )
                        if audit_repo:
                            await audit_repo.log_event(
                                actor_id=moderator_id,
                                action="unverified_kick_approved",
                                target=member.id,
                                result="success",
                                metadata={"deadline": threat_deadline_raw},
                            )
                        return "kicked"
                    except Exception as exc:
                        LOG.error("Failed to kick unverified member %s: %s", member.id, exc)
                        return "kick_failed"
                return "deadline_expired_pending_kick"
        except Exception:
            pass

    # Escalation: Step 1 -> Step 2 Threat
    next_count = reminder_count + 1
    next_level = 2 if next_count >= 2 else 1
    deadline_iso = (now + timedelta(hours=grace_hours)).isoformat() if next_level == 2 else None

    sent = False
    if bot:
        sent = await send_verification_prompt(member, bot, warning_level=next_level)
    else:
        text = REMINDER_LEVEL_2_THREAT if next_level >= 2 else REMINDER_LEVEL_1_TEXT
        try:
            await member.send(content=text)
            sent = True
        except Exception:
            sent = False

    step_name = "warning_threat" if next_level == 2 else "reminder_1"

    if users_repo:
        await users_repo.update_verification_reminder(
            user_id=member.id,
            step=step_name,
            reminder_count=next_count,
            threat_deadline_iso=deadline_iso,
        )

    return f"prompted_level_{next_level}" if sent else f"prompt_blocked_level_{next_level}"
