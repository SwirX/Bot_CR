"""Discord/store read helpers for dashboard (cached, on-demand)."""

from __future__ import annotations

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


def _role_details(member: discord.Member) -> list[dict[str, str]]:
    out = []
    for role in reversed([r for r in member.roles if r.name != "@everyone"]):
        out.append({"id": str(role.id), "name": role.name, "color": str(role.color)})
    return out


def _presence(member: discord.Member) -> str:
    try:
        return str(member.status)  # online / idle / dnd / offline
    except Exception:
        return "offline"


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
    members = [m for m in guild.members if not m.bot]
    # Bulk fetch store records in one batched call instead of N*3 sequential lookups.
    store_by_id: dict[str, dict] = {}
    try:
        ids = [m.id for m in members]
        for i in range(0, len(ids), 200):
            chunk = ids[i:i + 200]
            rows = await store.get_members(chunk)
            for row in rows or []:
                uid = str(row.get("user_id") or row.get("id") or row.get("$id") or "")
                if uid:
                    store_by_id[uid] = row
    except Exception:
        store_by_id = {}

    out = []
    for m in members:
        rec = store_by_id.get(str(m.id))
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
                "created_at": m.created_at.isoformat() if m.created_at else None,
                "presence": _presence(m),
                "roles": _role_names(m),
                "roles_detail": _role_details(m),
                "top_role": m.top_role.name if m.top_role else "",
                "top_role_color": str(m.top_role.color) if m.top_role else "#f2f3f5",
                "is_bot": m.bot,
                **v,
                "store": {
                    "xp": (rec or {}).get("xp"),
                    "level": (rec or {}).get("level"),
                    "messages": (rec or {}).get("messages_count") or (rec or {}).get("messages"),
                    "voice_seconds": (rec or {}).get("voice_seconds"),
                    "cell": (rec or {}).get("cell") or "",
                    "club_role": (rec or {}).get("club_role") or "",
                    "mc_username": (rec or {}).get("mc_username") or "",
                },
            }
        )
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


def _voice_members(channel) -> list[dict[str, Any]]:
    out = []
    try:
        for m in getattr(channel, "members", []) or []:
            out.append({
                "id": str(m.id),
                "name": m.name,
                "display_name": m.display_name,
                "avatar_url": str(m.display_avatar.url) if m.display_avatar else "",
                "self_mute": bool(getattr(m.voice, "self_mute", False)),
                "self_deaf": bool(getattr(m.voice, "self_deaf", False)),
                "mute": bool(getattr(m.voice, "mute", False)),
                "deaf": bool(getattr(m.voice, "deaf", False)),
                "streaming": bool(getattr(m.voice, "self_stream", False)),
                "camera": bool(getattr(m.voice, "self_video", False)),
            })
    except Exception:
        pass
    return out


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
        if isinstance(ch, (discord.VoiceChannel, discord.StageChannel)):
            info["voice_members"] = _voice_members(ch)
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
                "color": str(r.color),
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


# ── message serialization ───────────────────────────────────────────────
def _enum_name(value) -> str | None:
    if value is None:
        return None
    return getattr(value, "name", None) or str(value)


def _embed_to_dict(emb: discord.Embed) -> dict[str, Any]:
    def media(asset):
        if not asset:
            return None
        return {"url": asset.url, "proxy_url": getattr(asset, "proxy_url", None),
                "width": getattr(asset, "width", None), "height": getattr(asset, "height", None)}

    return {
        "title": emb.title,
        "type": _enum_name(getattr(emb, "type", None)),
        "description": emb.description,
        "url": emb.url,
        "color": f"#{emb.colour.value:06x}" if getattr(emb, "colour", None) and emb.colour.value else None,
        "timestamp": emb.timestamp.isoformat() if getattr(emb, "timestamp", None) else None,
        "fields": [{"name": f.name, "value": f.value, "inline": f.inline} for f in (emb.fields or [])],
        "author": ({"name": emb.author.name, "url": emb.author.url, "icon_url": emb.author.icon_url}
                   if getattr(emb, "author", None) and emb.author.name else None),
        "footer": ({"text": emb.footer.text, "icon_url": emb.footer.icon_url}
                   if getattr(emb, "footer", None) and emb.footer.text else None),
        "thumbnail": media(getattr(emb, "thumbnail", None)),
        "image": media(getattr(emb, "image", None)),
        "provider": ({"name": emb.provider.name, "url": emb.provider.url}
                     if getattr(emb, "provider", None) and emb.provider.name else None),
    }


_BUTTON_STYLES = {1: "primary", 2: "secondary", 3: "success", 4: "danger", 5: "link"}


def _components_to_list(components) -> list[dict[str, Any]]:
    rows = []
    for row in components or []:
        children = []
        for comp in getattr(row, "children", []) or []:
            ctype = getattr(comp, "type", None)
            if ctype is not None and str(ctype) in ("ComponentType.button", "button"):
                children.append({
                    "kind": "button",
                    "label": getattr(comp, "label", None),
                    "style": _BUTTON_STYLES.get(getattr(comp, "style", None).value if getattr(comp, "style", None) is not None else 2, "secondary"),
                    "emoji": str(comp.emoji) if getattr(comp, "emoji", None) else None,
                    "url": getattr(comp, "url", None),
                    "disabled": bool(getattr(comp, "disabled", False)),
                    "custom_id": getattr(comp, "custom_id", None),
                })
            elif ctype is not None and "select" in str(ctype):
                options = []
                for opt in getattr(comp, "options", []) or []:
                    options.append({"label": opt.label, "value": opt.value,
                                    "description": getattr(opt, "description", None),
                                    "emoji": str(opt.emoji) if getattr(opt, "emoji", None) else None})
                children.append({
                    "kind": "select",
                    "placeholder": getattr(comp, "placeholder", None) or "Make a selection",
                    "options": options,
                    "disabled": bool(getattr(comp, "disabled", False)),
                    "min_values": getattr(comp, "min_values", 1),
                    "max_values": getattr(comp, "max_values", 1),
                })
        if children:
            rows.append({"children": children})
    return rows


def _reactions_list(msg) -> list[dict[str, Any]]:
    out = []
    for r in getattr(msg, "reactions", []) or []:
        emoji = r.emoji
        out.append({
            "emoji": str(emoji),
            "count": r.count,
            "me": bool(r.me),
        })
    return out


def _author_dict(msg) -> dict[str, Any]:
    author = msg.author
    color = "#f2f3f5"
    try:
        if msg.guild:
            member = msg.guild.get_member(author.id)
            if member and member.top_role:
                c = str(member.top_role.color)
                if c and c not in ("#000000", "#010101"):
                    color = c
    except Exception:
        pass
    return {
        "id": str(author.id),
        "name": author.name,
        "display_name": getattr(author, "display_name", author.name),
        "global_name": getattr(author, "global_name", None),
        "bot": author.bot,
        "avatar_url": str(author.display_avatar.url) if author.display_avatar else "",
        "color": color,
    }


def serialize_message(msg) -> dict[str, Any]:
    """Message payload shared by the REST fetcher and the gateway cache."""
    return {
        "id": str(msg.id),
        "author": _author_dict(msg),
        "content": msg.content,
        "created_at": msg.created_at.replace(tzinfo=timezone.utc).isoformat() if msg.created_at else None,
        "edited_at": msg.edited_at.replace(tzinfo=timezone.utc).isoformat() if msg.edited_at else None,
        "attachments": [{"filename": a.filename, "url": a.url, "content_type": getattr(a, "content_type", None),
                         "width": getattr(a, "width", None), "height": getattr(a, "height", None)} for a in msg.attachments],
        "embeds": [_embed_to_dict(emb) for emb in msg.embeds],
        "embeds_count": len(msg.embeds),
        "components": _components_to_list(msg.components),
        "reactions": _reactions_list(msg),
        "stickers": [{"name": s.name, "id": str(s.id)} for s in getattr(msg, "stickers", []) or []],
        "pinned": msg.pinned,
        "mention_everyone": msg.mention_everyone,
        "mentions": [str(u.id) for u in msg.mentions],
        "role_mentions": [str(r.id) for r in msg.role_mentions],
        "reply_to_id": str(msg.reference.message_id) if msg.reference and msg.reference.message_id else None,
    }


def serialize_member(member) -> dict[str, Any]:
    """Small member payload for live presence/role updates."""
    return {
        "id": str(member.id),
        "name": getattr(member, "display_name", None) or getattr(member, "name", str(member.id)),
        "username": getattr(member, "name", None),
        "avatar_url": str(member.display_avatar.url) if getattr(member, "display_avatar", None) else "",
        "presence": _presence(member) if hasattr(member, "status") else "offline",
        "roles": [{"id": str(r.id), "name": r.name, "color": str(r.color)} for r in reversed([r for r in getattr(member, "roles", []) if r.name != "@everyone"])],
    }


async def fetch_channel_messages(bot, channel_id: int, limit: int = 50, before: str | None = None,
                                 after: str | None = None) -> dict[str, Any]:
    channel = bot.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except Exception as exc:
            raise ValueError(f"Channel not found or inaccessible: {exc}")
    if not isinstance(channel, (discord.TextChannel, discord.Thread, discord.VoiceChannel, discord.StageChannel, discord.DMChannel, discord.GroupChannel)):
        if not hasattr(channel, "history"):
            raise ValueError("Channel does not support message history")

    before_obj = None
    if before:
        try:
            before_obj = discord.Object(id=int(before))
        except Exception:
            before_obj = None
    after_obj = None
    if after:
        try:
            after_obj = discord.Object(id=int(after))
        except Exception:
            after_obj = None
    messages = []
    async for msg in channel.history(limit=max(1, min(limit, 100)), before=before_obj, after=after_obj):
        messages.append(serialize_message(msg))
    oldest_id = messages[-1]["id"] if messages else None
    return {
        "channel": {"id": str(getattr(channel, 'id', channel_id)), "name": getattr(channel, 'name', str(channel_id)), "type": str(getattr(channel, 'type', ''))},
        "messages": messages,
        "next_before": oldest_id,
    }
