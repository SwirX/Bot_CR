"""Discord/store read helpers for dashboard (cached, on-demand)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import discord

import config
from data.store import store


def get_guild(bot) -> discord.Guild | None:
    if not config.GUILD_ID:
        return bot.guilds[0] if bot.guilds else None
    g = bot.get_guild(config.GUILD_ID)
    if g:
        return g
    return bot.guilds[0] if bot.guilds else None


def _role_names(member: discord.Member, limit: int = 12) -> list[str]:
    roles = [r.name for r in member.roles if r.name != "@everyone"]
    roles = list(reversed(roles))  # high to low
    return roles[:limit]


def member_verified_state(member: discord.Member, record: dict | None) -> dict[str, Any]:
    verified_role = discord.utils.get(member.guild.roles, name=config.ROLE_VERIFIED) if member.guild else None
    temp_role = discord.utils.get(member.guild.roles, name=config.ROLE_TEMP) if member.guild else None
    has_verified_role = bool(verified_role and verified_role in member.roles)
    has_temp_role = bool(temp_role and temp_role in member.roles)
    record_verified = bool((record or {}).get("verified"))
    is_verified = has_verified_role or record_verified
    status = "verified" if is_verified else ("pending" if has_temp_role else "unverified")
    return {
        "status": status,
        "is_verified": is_verified,
        "record_verified": record_verified,
        "has_verified_role": has_verified_role,
        "has_temp_role": has_temp_role,
    }


async def fetch_members_snapshot(bot) -> list[dict[str, Any]]:
    guild = get_guild(bot)
    if guild is None:
        return []
    users_repo = getattr(bot, "users_repo", None)
    stats_repo = getattr(bot, "stats_repo", None)
    out = []
    members = list(guild.members)
    for m in members:
        if m.bot:
            continue
        rec = None
        stats_rec = None
        if users_repo:
            try:
                rec = await users_repo.get_verification(m.id)
            except Exception:
                rec = None
        if stats_repo:
            try:
                stats_rec = await stats_repo.get_stats(m.id)
            except Exception:
                stats_rec = None
        if rec is None:
            try:
                rec = await store.get_member(m.id)
            except Exception:
                rec = None
        v = member_verified_state(m, rec)
        out.append(
            {
                "id": str(m.id),
                "name": m.name,
                "display_name": m.display_name,
                "global_name": getattr(m, "global_name", None),
                "nick": m.nick,
                "real_name": (rec or {}).get("real_name") or "",
                "avatar_url": str(m.display_avatar.url) if m.display_avatar else "",
                "joined_at": m.joined_at.isoformat() if m.joined_at else None,
                "roles": _role_names(m),
                "top_role": m.top_role.name if m.top_role else "",
                "is_bot": m.bot,
                **v,
                "store": {
                    "xp": (stats_rec or rec or {}).get("xp"),
                    "level": (stats_rec or rec or {}).get("level"),
                    "messages": (stats_rec or rec or {}).get("messages_count") or (rec or {}).get("messages"),
                    "voice_seconds": (stats_rec or rec or {}).get("voice_seconds"),
                    "cell": (rec or {}).get("cell") or "",
                    "club_role": (rec or {}).get("club_role") or "",
                    "mc_username": (rec or {}).get("mc_username") or "",
                },
            }
        )
    # stable sort: verified last? no, easier to browse; sort by status then display name
    order = {"pending": 0, "unverified": 1, "verified": 2}
    out.sort(key=lambda x: (order.get(x["status"], 9), (x.get("display_name") or "").lower()))
    return out


def _overwrite_to_dict(target, ow: discord.PermissionOverwrite) -> dict[str, Any]:
    allow, deny = ow.pair()
    def perms(p: discord.Permissions):
        return [name for name, val in p if val]
    return {
        "target_type": "role" if isinstance(target, discord.Role) else "member",
        "target_id": str(getattr(target, "id", "")),
        "target_name": getattr(target, "name", str(target)),
        "allow": perms(allow),
        "deny": perms(deny),
    }


def channel_permissions_view(channel: discord.abc.GuildChannel) -> dict[str, Any]:
    guild = channel.guild
    everyone = guild.default_role
    base_everyone = channel.permissions_for(everyone)
    overwrites = []
    try:
        for target, ow in channel.overwrites.items():
            overwrites.append(_overwrite_to_dict(target, ow))
    except Exception:
        overwrites = []
    # summarize who can view/use
    can_view_roles = []
    can_send_roles = []
    can_connect_roles = []
    try:
        roles = [everyone] + [r for r in guild.roles if r != everyone]
        for r in roles:
            try:
                p = channel.permissions_for(r)
            except Exception:
                continue
            name = "@everyone" if r == everyone else r.name
            if getattr(p, "view_channel", False):
                can_view_roles.append(name)
            if isinstance(channel, discord.TextChannel) and getattr(p, "send_messages", False):
                can_send_roles.append(name)
            if isinstance(channel, (discord.VoiceChannel, discord.StageChannel)) and getattr(p, "connect", False):
                can_connect_roles.append(name)
    except Exception:
        pass
    return {
        "everyone": {
            "view_channel": getattr(base_everyone, "view_channel", None),
            "send_messages": getattr(base_everyone, "send_messages", None),
            "connect": getattr(base_everyone, "connect", None),
            "read_message_history": getattr(base_everyone, "read_message_history", None),
        },
        "can_view_roles": can_view_roles,
        "can_send_roles": can_send_roles,
        "can_connect_roles": can_connect_roles,
        "overwrites": overwrites,
    }


async def fetch_server_structure(bot) -> dict[str, Any]:
    guild = get_guild(bot)
    if guild is None:
        return {"guild": None, "categories": [], "uncategorized": [], "roles": []}

    def ch_info(ch):
        info = {
            "id": str(ch.id),
            "name": ch.name,
            "type": str(ch.type),
            "position": getattr(ch, "position", 0),
            "topic": getattr(ch, "topic", None),
            "nsfw": getattr(ch, "nsfw", False),
        }
        info["permissions"] = channel_permissions_view(ch)
        return info

    categories = []
    try:
        for cat in sorted(guild.categories, key=lambda c: c.position):
            channels = [ch_info(ch) for ch in sorted(cat.channels, key=lambda c: getattr(c, "position", 0))]
            cat_info = {
                "id": str(cat.id),
                "name": cat.name,
                "position": cat.position,
                "channels": channels,
                "permissions": channel_permissions_view(cat),
            }
            categories.append(cat_info)
    except Exception:
        categories = []

    uncategorized = []
    try:
        for ch in sorted([c for c in guild.channels if getattr(c, "category", None) is None and not isinstance(c, discord.CategoryChannel)], key=lambda c: getattr(c, "position", 0)):
            uncategorized.append(ch_info(ch))
    except Exception:
        uncategorized = []

    roles = []
    try:
        for r in sorted(guild.roles, key=lambda r: r.position, reverse=True):
            roles.append({
                "id": str(r.id),
                "name": r.name,
                "position": r.position,
                "mentionable": r.mentionable,
                "hoist": r.hoist,
                "managed": r.managed,
                "members_count": len(r.members),
                "permissions": [name for name, val in r.permissions if val],
            })
    except Exception:
        roles = []

    return {
        "guild": {
            "id": str(guild.id),
            "name": guild.name,
            "member_count": guild.member_count,
            "icon_url": str(guild.icon.url) if guild.icon else "",
        },
        "categories": categories,
        "uncategorized": uncategorized,
        "roles": roles,
    }


async def fetch_channel_messages(bot, channel_id: int, limit: int = 50, before: str | None = None) -> dict[str, Any]:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    channel = bot.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except Exception as exc:
            raise ValueError(f"Channel not found or inaccessible: {exc}")
    if not isinstance(channel, (discord.TextChannel, discord.Thread)):
        # allow forum threads? basic text types
        if not hasattr(channel, "history"):
            raise ValueError("Channel does not support message history")

    before_obj = None
    if before:
        try:
            before_obj = discord.Object(id=int(before))
        except Exception:
            before_obj = None
    messages = []
    async for msg in channel.history(limit=max(1, min(limit, 100)), before=before_obj):
        messages.append({
            "id": str(msg.id),
            "author": {
                "id": str(msg.author.id),
                "name": msg.author.name,
                "display_name": getattr(msg.author, "display_name", msg.author.name),
                "bot": msg.author.bot,
                "avatar_url": str(msg.author.display_avatar.url) if msg.author.display_avatar else "",
            },
            "content": msg.content,
            "created_at": msg.created_at.replace(tzinfo=timezone.utc).isoformat() if msg.created_at else None,
            "edited_at": msg.edited_at.replace(tzinfo=timezone.utc).isoformat() if msg.edited_at else None,
            "attachments": [{"filename": a.filename, "url": a.url} for a in msg.attachments],
            "embeds_count": len(msg.embeds),
            "mention_everyone": msg.mention_everyone,
            "mentions": [str(u.id) for u in msg.mentions],
            "role_mentions": [str(r.id) for r in msg.role_mentions],
            "pinned": msg.pinned,
        })
    oldest_id = messages[-1]["id"] if messages else None
    return {
        "channel": {"id": str(getattr(channel, 'id', channel_id)), "name": getattr(channel, 'name', str(channel_id)), "type": str(getattr(channel, 'type', ''))},
        "messages": messages,
        "next_before": oldest_id,
    }
