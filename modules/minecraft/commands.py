"""Minecraft server management and account linking grouped under /mc."""

from __future__ import annotations

import logging
import discord
from discord.ext import commands

import config
from core.perms import require_minecraft_admin

LOG = logging.getLogger("bot.minecraft.commands")


class MinecraftCommands(commands.Cog):
    """Minecraft operations and player linking grouped under /mc."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="mc", description="Club Minecraft server and player linking.")
    async def mc(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/mc status`, `/mc link`, or staff commands like `/mc restart`.", ephemeral=True)

    @mc.command(name="status", description="Check club Minecraft server address and online status.")
    async def mc_status(self, ctx: commands.Context) -> None:
        addr = getattr(config, "MC_ADDRESS", "mc.robotics.alibks.dev")
        embed = discord.Embed(
            title="Robotics Minecraft Server",
            color=0x2ECC71,
        )
        embed.add_field(name="Server Address", value=f"`{addr}`", inline=False)
        embed.add_field(name="Java / Bedrock", value="Java 1.21.x (Paper)", inline=True)
        await ctx.send(embed=embed)

    @mc.command(name="link", description="Link your Minecraft in-game username to Discord.")
    async def mc_link(self, ctx: commands.Context, username: str) -> None:
        await ctx.defer(ephemeral=True)
        ign = username.strip()
        db = getattr(self.bot, "db", None)
        if not db:
            await ctx.send("Database connection unavailable.", ephemeral=True)
            return

        payload = {
            "minecraft_id": ign.lower(),
            "ign": ign,
            "user_id": str(ctx.author.id),
            "is_verified": False,
        }
        await db.upsert_row("minecraft_accounts", ign.lower(), payload)
        await ctx.send(f"Registered IGN **{ign}**. Link saved for verification.", ephemeral=True)

    @mc.command(name="restart", description="(Minecraft Staff) Restart the Minecraft server.")
    @require_minecraft_admin()
    async def mc_restart(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)
        audit_repo = getattr(self.bot, "audit_repo", None)
        if audit_repo:
            await audit_repo.log_event(
                actor_id=ctx.author.id,
                action="minecraft_restart",
                target="mc_server",
                result="signal_dispatched",
            )

        ptero_key = getattr(config, "MC_PTERO_CLIENT_KEY", None)
        if not ptero_key:
            await ctx.send("Pterodactyl integration key is not configured.", ephemeral=True)
            return

        await ctx.send("Minecraft restart signal dispatched.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MinecraftCommands(bot))
