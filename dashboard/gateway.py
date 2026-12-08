"""Discord gateway listeners feeding the dashboard realtime cache."""

from __future__ import annotations

import discord

import config
from dashboard.discord_api import _voice_members, serialize_member, serialize_message
from dashboard.realtime import MESSAGE_CACHE, publish

_registered_bots: set[int] = set()


def _in_scope(channel) -> bool:
    if isinstance(channel, (discord.DMChannel, discord.GroupChannel)):
        return True
    guild = getattr(channel, "guild", None)
    if guild is None:
        return False
    return not config.GUILD_ID or guild.id == config.GUILD_ID


def _publish_voice(channel) -> None:
    if channel is None:
        return
    publish({
        "type": "voice",
        "channel_id": str(channel.id),
        "members": _voice_members(channel),
    })


def _publish_reactions(reaction) -> None:
    message = getattr(reaction, "message", None)
    if message is None or not _in_scope(message.channel):
        return
    reactions = [{"emoji": str(r.emoji), "count": r.count, "me": bool(r.me)} for r in message.reactions]
    cached = MESSAGE_CACHE.get(message.channel.id, message.id)
    if cached is not None:
        cached["reactions"] = reactions
        MESSAGE_CACHE.upsert(message.channel.id, cached)
    publish({
        "type": "reaction_update",
        "channel_id": str(message.channel.id),
        "message_id": str(message.id),
        "reactions": reactions,
    })


def register(bot) -> None:
    """Attach dashboard listeners to the bot (idempotent)."""
    if id(bot) in _registered_bots:
        return
    _registered_bots.add(id(bot))

    async def on_message(message):
        if not _in_scope(message.channel):
            return
        payload = serialize_message(message)
        MESSAGE_CACHE.upsert(message.channel.id, payload)
        publish({"type": "message_create", "channel_id": str(message.channel.id), "message": payload})

    async def on_message_edit(before, after):
        if not _in_scope(after.channel):
            return
        payload = serialize_message(after)
        MESSAGE_CACHE.upsert(after.channel.id, payload)
        publish({"type": "message_update", "channel_id": str(after.channel.id), "message": payload})

    async def on_message_delete(message):
        if not _in_scope(message.channel):
            return
        cached = MESSAGE_CACHE.mark_deleted(message.channel.id, message.id)
        payload = cached or {"id": str(message.id), "deleted": True}
        publish({"type": "message_delete", "channel_id": str(message.channel.id), "message_id": str(message.id), "message": payload})

    async def on_bulk_message_delete(messages):
        for message in messages:
            await on_message_delete(message)

    async def on_reaction_add(reaction, user):
        _publish_reactions(reaction)

    async def on_reaction_remove(reaction, user):
        _publish_reactions(reaction)

    async def on_reaction_clear(message, reactions):
        _publish_reactions_reactions(message, reactions)

    async def on_reaction_clear_emoji(reaction):
        _publish_reactions(reaction)

    def _publish_reactions_reactions(message, reactions):
        if not _in_scope(message.channel):
            return
        payload = [{"emoji": str(r.emoji), "count": r.count, "me": bool(r.me)} for r in message.reactions]
        cached = MESSAGE_CACHE.get(message.channel.id, message.id)
        if cached is not None:
            cached["reactions"] = payload
            MESSAGE_CACHE.upsert(message.channel.id, cached)
        publish({"type": "reaction_update", "channel_id": str(message.channel.id), "message_id": str(message.id), "reactions": payload})

    async def on_voice_state_update(member, before, after):
        seen = set()
        for channel in (before.channel, after.channel):
            if channel is None or channel.id in seen:
                continue
            seen.add(channel.id)
            _publish_voice(channel)

    async def on_presence_update(before, after):
        guild = getattr(after, "guild", None)
        if guild is None or (config.GUILD_ID and guild.id != config.GUILD_ID):
            return
        publish({"type": "presence", "user_id": str(after.id), "status": str(getattr(after, "status", "offline"))})

    async def on_member_update(before, after):
        guild = getattr(after, "guild", None)
        if guild is None or (config.GUILD_ID and guild.id != config.GUILD_ID):
            return
        publish({"type": "member_update", "member": serialize_member(after)})

    listeners = [
        (on_message, "on_message"),
        (on_message_edit, "on_message_edit"),
        (on_message_delete, "on_message_delete"),
        (on_bulk_message_delete, "on_bulk_message_delete"),
        (on_reaction_add, "on_reaction_add"),
        (on_reaction_remove, "on_reaction_remove"),
        (on_reaction_clear, "on_reaction_clear"),
        (on_reaction_clear_emoji, "on_reaction_clear_emoji"),
        (on_voice_state_update, "on_voice_state_update"),
        (on_presence_update, "on_presence_update"),
        (on_member_update, "on_member_update"),
    ]
    for callback, name in listeners:
        bot.add_listener(callback, name)
