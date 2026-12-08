"""Club events and competitions slash command group."""

from __future__ import annotations

import logging
from typing import Literal

import discord
from discord.ext import commands

from core.perms import Capability, has_capability

LOG = logging.getLogger("bot.event.commands")


class EventCommands(commands.Cog):
    """Club event planning and RSVPs grouped under /event."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="event", description="Club events, workshops, and competitions.")
    async def event(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/event list`, `/event create`, `/event view`, or `/event rsvp`.", ephemeral=True)

    @event.command(name="list", description="List upcoming club events and competitions.")
    async def list_events(self, ctx: commands.Context, status: Literal["upcoming", "active", "completed", "cancelled"] = "upcoming") -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "events_repo", None)
        if not repo:
            await ctx.send("Event service unavailable.", ephemeral=True)
            return

        rows = await repo.list_events(status=status, limit=15)
        if not rows:
            await ctx.send(f"No {status} events found.", ephemeral=True)
            return

        lines = []
        for e in rows:
            starts = (e.get("starts_at") or "")[:16].replace("T", " ")
            lines.append(f"`{e.get('item_id')}` **{e.get('title')}** [{e.get('item_type')}] — Starts: {starts} ({e.get('location')})")

        embed = discord.Embed(title=f"Club Events ({status.capitalize()})", description="\n".join(lines), color=0x9B59B6)
        await ctx.send(embed=embed)

    @event.command(name="create", description="Schedule a new workshop, hackathon, or meeting.")
    async def create_event(
        self,
        ctx: commands.Context,
        title: str,
        starts_at_iso: str,
        item_type: Literal["event", "workshop", "competition", "hackathon"] = "event",
        location: str = "Discord / Robotics Club",
        description: str = "",
    ) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "events_repo", None)
        if not repo:
            return

        created = await repo.create_event(
            title=title,
            organizer_user_id=ctx.author.id,
            starts_at_iso=starts_at_iso,
            item_type=item_type,
            location=location,
            description=description,
        )
        await ctx.send(f"Scheduled {item_type}: **{title}** (`{created.get('item_id')}`).")

    @event.command(name="view", description="View details and RSVP status for an event.")
    async def view_event(self, ctx: commands.Context, event_id: str) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "events_repo", None)
        item = await repo.get_event(event_id) if repo else None
        if not item:
            await ctx.send("Event not found.", ephemeral=True)
            return

        embed = discord.Embed(title=f"Event: {item.get('title')}", description=item.get("description") or "No description", color=0x9B59B6)
        embed.add_field(name="Type", value=str(item.get("item_type")).capitalize(), inline=True)
        embed.add_field(name="Status", value=str(item.get("status")).capitalize(), inline=True)
        embed.add_field(name="Location", value=str(item.get("location")), inline=True)
        embed.add_field(name="Starts At", value=(item.get("starts_at") or "")[:19].replace("T", " "), inline=True)
        embed.add_field(name="Organizer", value=f"<@{item.get('organizer_user_id')}>", inline=True)
        await ctx.send(embed=embed)

    @event.command(name="rsvp", description="RSVP to confirm your attendance for an event.")
    async def rsvp_event(self, ctx: commands.Context, event_id: str) -> None:
        await ctx.defer(ephemeral=True)
        repo = getattr(self.bot, "events_repo", None)
        item = await repo.get_event(event_id) if repo else None
        if not item:
            await ctx.send("Event not found.", ephemeral=True)
            return

        settings_repo = getattr(self.bot, "settings_repo", None)
        if settings_repo:
            rsvp_key = f"rsvp:{event_id}:{ctx.author.id}"
            await settings_repo.set_setting(rsvp_key, "confirmed", description=f"RSVP for {item.get('title')}")

        await ctx.send(f"Your RSVP for **{item.get('title')}** has been confirmed!", ephemeral=True)

    @event.command(name="cancel", description="Cancel an event (organizer or leader only).")
    async def cancel_event(self, ctx: commands.Context, event_id: str) -> None:
        await ctx.defer(ephemeral=True)
        repo = getattr(self.bot, "events_repo", None)
        item = await repo.get_event(event_id) if repo else None
        if not item:
            await ctx.send("Event not found.", ephemeral=True)
            return

        is_organizer = str(item.get("organizer_user_id")) == str(ctx.author.id)
        if not (is_organizer or has_capability(ctx.author, Capability.CELL_LEADER)):
            await ctx.send("Permission denied. Only organizer or Cell Leader can cancel this event.", ephemeral=True)
            return

        await repo.update_status(event_id, "cancelled")
        await ctx.send(f"Event **{item.get('title')}** has been cancelled.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(EventCommands(bot))
