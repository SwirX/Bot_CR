"""Dashboard actions that control the bot (send messages, buttons, etc.)."""

from __future__ import annotations

from typing import Any

import discord

import config
from dashboard import audit
from dashboard.discord_api import get_guild


def _parse_mentions(text: str) -> discord.AllowedMentions:
    # Safe by default: allow explicit user/role mentions present in content, no @everyone unless typed.
    return discord.AllowedMentions(everyone="@everyone" in text or "@here" in text, users=True, roles=True, replied_user=True)


async def send_channel_message(bot, *, channel_id: int, content: str, actor: dict | None = None,
                               allow_everyone: bool = False, reply_to: int | None = None,
                               attachment: Any = None) -> dict[str, Any]:
    channel = bot.get_channel(channel_id)
    if channel is None:
        channel = await bot.fetch_channel(channel_id)
    if not isinstance(channel, (discord.TextChannel, discord.Thread, discord.VoiceChannel, discord.StageChannel, discord.DMChannel, discord.GroupChannel)):
        raise ValueError("Target is not a text channel/thread")
    if not (content and content.strip()) and attachment is None:
        raise ValueError("Message content is empty")
    allowed = discord.AllowedMentions(everyone=allow_everyone, users=True, roles=True, replied_user=True)
    kwargs: dict[str, Any] = {"allowed_mentions": allowed}
    if content and content.strip():
        kwargs["content"] = content.strip()
    if reply_to:
        kwargs["reference"] = discord.MessageReference(
            message_id=reply_to, channel_id=channel_id, fail_if_not_exists=False)
    if attachment is not None:
        import io
        kwargs["file"] = discord.File(io.BytesIO(attachment["data"]), filename=attachment["filename"])
    msg = await channel.send(**kwargs)
    audit.log("send_message", actor, {"channel_id": str(channel_id), "message_id": str(msg.id), "reply_to": reply_to})
    return {"ok": True, "message_id": str(msg.id), "channel_id": str(channel_id)}


async def send_dm(bot, *, user_id: int, content: str, actor: dict | None = None) -> dict[str, Any]:
    guild = get_guild(bot)
    user = bot.get_user(user_id)
    if user is None:
        try:
            user = await bot.fetch_user(user_id)
        except Exception as exc:
            raise ValueError(f"User not found: {exc}")
    if not content or not content.strip():
        raise ValueError("Message content is empty")
    try:
        msg = await user.send(content=content.strip(), allowed_mentions=discord.AllowedMentions(users=True, roles=True))
    except discord.Forbidden:
        raise ValueError("Cannot DM user (DMs closed or not reachable)")
    audit.log("send_dm", actor, {"user_id": str(user_id), "message_id": str(msg.id)})
    return {"ok": True, "message_id": str(msg.id), "user_id": str(user_id)}


def available_predefined_actions(bot) -> list[dict[str, str]]:
    actions = [
        {
            "id": "verification_start",
            "label": "Verification / onboarding button",
            "description": "Sends the onboarding button (name/gender form) used to verify members.",
        },
        {
            "id": "birthday_set",
            "label": "Birthday set button",
            "description": "Sends a button that opens the birthday modal.",
        },
    ]
    return actions


async def send_predefined_action(bot, *, channel_id: int, action_id: str, message: str | None = None,
                                 actor: dict | None = None) -> dict[str, Any]:
    channel = bot.get_channel(channel_id)
    if channel is None:
        channel = await bot.fetch_channel(channel_id)
    if not isinstance(channel, (discord.TextChannel, discord.Thread)):
        raise ValueError("Target is not a text channel/thread")

    content = (message or "").strip()
    view = None
    if action_id == "verification_start":
        onboarding = bot.get_cog("Onboarding")
        if onboarding is None:
            raise ValueError("Onboarding cog is not loaded")
        from cogs.onboarding import StartOnboardingView
        view = StartOnboardingView(onboarding)
        if not content:
            content = (
                "👋 Welcome! To finish verification/onboarding, click the button below and enter "
                "your real full name and gender (and optional birthday)."
            )
    elif action_id == "birthday_set":
        onboarding = bot.get_cog("Onboarding")
        if onboarding is None:
            raise ValueError("Onboarding cog is not loaded")
        from cogs.onboarding import BirthdayPromptView
        view = BirthdayPromptView(onboarding)
        if not content:
            content = "🎂 Click the button below to set your birthday."
    else:
        raise ValueError(f"Unknown predefined action: {action_id}")

    msg = await channel.send(content=content, view=view, allowed_mentions=discord.AllowedMentions(users=True, roles=True))
    audit.log("send_predefined_action", actor, {"channel_id": str(channel_id), "action_id": action_id, "message_id": str(msg.id)})
    return {"ok": True, "message_id": str(msg.id), "channel_id": str(channel_id), "action_id": action_id}
