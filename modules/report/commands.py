"""Activity reporting slash commands."""

from __future__ import annotations

import logging
import discord
from discord.ext import commands

from core.perms import Capability, has_capability
from modules.report.service import generate_activity_report

LOG = logging.getLogger("bot.report.commands")


class ReportCommands(commands.Cog):
    """Operational summaries and activity reporting grouped under /report."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="report", description="Activity and operational metrics reporting.")
    async def report(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/report monthly` to view operational reports.", ephemeral=True)

    @report.command(name="monthly", description="Generate consolidated monthly activity report.")
    async def monthly_report(
        self,
        ctx: commands.Context,
        month: int | None = None,
        year: int | None = None,
        unit: str = "IT Cell",
    ) -> None:
        await ctx.defer(ephemeral=False)
        if not has_capability(ctx.author, Capability.IT_MEMBER):
            await ctx.send("Permission denied. IT Cell or leadership only.", ephemeral=True)
            return

        data = await generate_activity_report(self.bot, month=month, year=year, unit=unit)

        embed = discord.Embed(
            title=f"Monthly Activity Report: {data['unit']}",
            description=f"Reporting Period: **{data['month']}/{data['year']}**",
            color=0x2ECC71,
        )
        embed.add_field(name="Total Tasks", value=str(data["total_tasks"]), inline=True)
        embed.add_field(name="Completed Tasks", value=str(data["completed_tasks"]), inline=True)
        embed.add_field(name="Completion Rate", value=data["task_completion_rate"], inline=True)
        embed.add_field(name="Open Tickets", value=str(data["open_tickets"]), inline=True)
        embed.add_field(name="Resolved Tickets", value=str(data["resolved_tickets"]), inline=True)
        embed.add_field(name="Security/Audit Actions", value=str(data["audit_events_count"]), inline=True)

        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ReportCommands(bot))
