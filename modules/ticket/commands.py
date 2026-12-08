"""Support tickets slash command group."""

from __future__ import annotations

import logging
from typing import Literal

import discord
from discord.ext import commands

from core.perms import Capability, has_capability
from modules.ticket.views import TicketControlView

LOG = logging.getLogger("bot.ticket.commands")


class TicketCommands(commands.Cog):
    """Club support and request tickets grouped under /ticket."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="ticket", description="Support and help tickets.")
    async def ticket(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/ticket create`, `/ticket list`, `/ticket claim`, or `/ticket close`.", ephemeral=True)

    @ticket.command(name="create", description="Open a new support or inquiry ticket.")
    async def create_ticket(self, ctx: commands.Context, subject: str) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tickets_repo", None)
        if not repo:
            await ctx.send("Ticket repository unavailable.", ephemeral=True)
            return

        tkt = await repo.create_ticket(
            creator_user_id=ctx.author.id,
            channel_id=ctx.channel.id,
            subject=subject,
        )
        tid = tkt.get("ticket_id")
        view = TicketControlView(self.bot, tid)

        embed = discord.Embed(
            title=f"Support Ticket: {subject}",
            description=f"Ticket ID: `{tid}`\nOpened by: {ctx.author.mention}\nChannel: {ctx.channel.mention}",
            color=0x3498DB,
        )
        await ctx.send(embed=embed, view=view)

    @ticket.command(name="list", description="List active or resolved tickets.")
    async def list_tickets(self, ctx: commands.Context, status: Literal["open", "claimed", "resolved", "closed"] = "open") -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tickets_repo", None)
        if not repo:
            return

        rows = await repo.list_tickets(status=status, limit=15)
        if not rows:
            await ctx.send(f"No tickets with status `{status}` found.", ephemeral=True)
            return

        lines = []
        for t in rows:
            created = (t.get("created_at") or "")[:16].replace("T", " ")
            lines.append(f"`{t.get('ticket_id')}` **{t.get('subject')}** (<@{t.get('creator_user_id')}>) — {created}")

        embed = discord.Embed(title=f"Support Tickets ({status.upper()})", description="\n".join(lines), color=0x3498DB)
        await ctx.send(embed=embed)

    @ticket.command(name="claim", description="(Staff) Claim a ticket for resolution.")
    async def claim_ticket(self, ctx: commands.Context, ticket_id: str) -> None:
        await ctx.defer(ephemeral=False)
        if not has_capability(ctx.author, Capability.IT_MEMBER):
            await ctx.send("Permission denied. Staff only.", ephemeral=True)
            return

        repo = getattr(self.bot, "tickets_repo", None)
        if repo:
            await repo.update_status(ticket_id, "claimed")
            await ctx.send(f"Ticket `{ticket_id}` claimed by {ctx.author.mention}.")

    @ticket.command(name="close", description="Close an active ticket.")
    async def close_ticket(self, ctx: commands.Context, ticket_id: str) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tickets_repo", None)
        if not repo:
            return

        tkt = await repo.get_ticket(ticket_id)
        if not tkt:
            await ctx.send("Ticket not found.", ephemeral=True)
            return

        is_creator = str(tkt.get("creator_user_id")) == str(ctx.author.id)
        is_staff = has_capability(ctx.author, Capability.IT_MEMBER)
        if not (is_creator or is_staff):
            await ctx.send("Permission denied. Only ticket creator or staff can close this ticket.", ephemeral=True)
            return

        await repo.update_status(ticket_id, "closed")
        await ctx.send(f"Ticket `{ticket_id}` closed by {ctx.author.mention}.")


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(TicketCommands(bot))
