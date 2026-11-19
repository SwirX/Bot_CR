"""Modernized meeting commands with voice session tracking."""

from __future__ import annotations

import json
import logging
from typing import Any

import discord
from discord.ext import commands

LOG = logging.getLogger("bot.meeting.commands")


class MeetingCommands(commands.Cog):
    """Voice channel meeting orchestration and automatic attendee logging."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        # Maps user_id -> (meeting_id, attendance_id, joined_at_iso)
        self._active_sessions: dict[int, tuple[str, str, str]] = {}

    @commands.hybrid_group(name="meeting", description="Voice meeting orchestration tools.")
    async def meeting(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/meeting start`, `/meeting end`, or `/meeting info`.", ephemeral=True)

    @meeting.command(name="start", description="Start an official meeting in your current voice channel.")
    async def start(self, ctx: commands.Context, topic: str = "General Meeting", private: bool = False) -> None:
        await ctx.defer(ephemeral=False)
        author = ctx.author
        if not isinstance(author, discord.Member) or not author.voice or not author.voice.channel:
            await ctx.send("You must be connected to a voice channel to start a meeting.", ephemeral=True)
            return

        vc = author.voice.channel
        meetings_repo = getattr(self.bot, "meetings_repo", None)
        if not meetings_repo:
            await ctx.send("Meeting service unavailable.", ephemeral=True)
            return

        existing = await meetings_repo.get_active_meeting(vc.id)
        if existing:
            await ctx.send(f"A meeting is already active in {vc.mention}: **{existing.get('topic')}**", ephemeral=True)
            return

        # Snapshot permissions
        snapshot = {}
        for target, overwrite in vc.overwrites.items():
            target_key = f"role:{target.id}" if isinstance(target, discord.Role) else f"member:{target.id}"
            snapshot[target_key] = overwrite._values

        meeting = await meetings_repo.create_meeting(
            channel_id=vc.id,
            channel_name=vc.name,
            host_user_id=author.id,
            topic=topic,
            permission_snapshot=json.dumps(snapshot),
        )

        # Log current members
        for member in vc.members:
            if not member.bot:
                att_id = await meetings_repo.record_attendee_join(meeting["meeting_id"], member.id)
                self._active_sessions[member.id] = (meeting["meeting_id"], att_id, meeting["started_at"])

        embed = discord.Embed(
            title=f"Meeting Started: {topic}",
            description=f"Host: {author.mention}\nChannel: {vc.mention}\nAttendees: {len(vc.members)}",
            color=0x00FF88,
        )
        await ctx.send(embed=embed)

    @meeting.command(name="end", description="End the active meeting in your voice channel.")
    async def end(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=False)
        author = ctx.author
        if not isinstance(author, discord.Member) or not author.voice or not author.voice.channel:
            await ctx.send("You must be connected to the meeting voice channel.", ephemeral=True)
            return

        vc = author.voice.channel
        meetings_repo = getattr(self.bot, "meetings_repo", None)
        if not meetings_repo:
            return

        meeting = await meetings_repo.get_active_meeting(vc.id)
        if not meeting:
            await ctx.send(f"No active meeting found in {vc.mention}.", ephemeral=True)
            return

        # Close all active attendee records
        for member in vc.members:
            sess = self._active_sessions.pop(member.id, None)
            if sess:
                _, att_id, joined_at = sess
                await meetings_repo.record_attendee_leave(att_id, joined_at)

        await meetings_repo.end_meeting(meeting["meeting_id"])
        embed = discord.Embed(
            title=f"Meeting Concluded: {meeting.get('topic')}",
            description=f"Host: <@{meeting.get('host_user_id')}>\nChannel: {vc.mention}",
            color=0x00FF88,
        )
        embed.add_field(name="Attendees at Adjournment", value=str(len(vc.members)), inline=True)
        embed.add_field(name="Attendance Records", value="Logged to Database", inline=True)
        await ctx.send(embed=embed)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState) -> None:
        if member.bot or before.channel == after.channel:
            return

        meetings_repo = getattr(self.bot, "meetings_repo", None)
        if not meetings_repo:
            return

        # Leaving meeting channel
        if before.channel:
            sess = self._active_sessions.pop(member.id, None)
            if sess:
                _, att_id, joined_at = sess
                await meetings_repo.record_attendee_leave(att_id, joined_at)

        # Joining meeting channel
        if after.channel:
            meeting = await meetings_repo.get_active_meeting(after.channel.id)
            if meeting:
                att_id = await meetings_repo.record_attendee_join(meeting["meeting_id"], member.id)
                self._active_sessions[member.id] = (meeting["meeting_id"], att_id, meeting.get("started_at", ""))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MeetingCommands(bot))
