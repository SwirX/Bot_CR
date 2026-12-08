"""Administrative slash commands for hot-reload, status, and command sync."""

from __future__ import annotations

import os
import resource
from typing import Literal

import discord
from discord.ext import commands

from core.perms import require_admin


class SystemAdmin(commands.Cog):
    """System commands for runtime bot management and zero-downtime hot-reload."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="system", description="Bot administration and runtime control.")
    @require_admin()
    async def system(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Specify a subcommand: reload, load, unload, modules, sync, status.", ephemeral=True)

    @system.command(name="reload", description="Hot-reload an extension without restarting the bot.")
    async def reload_module(self, ctx: commands.Context, module_name: str) -> None:
        await ctx.defer(ephemeral=True)
        mgr = getattr(self.bot, "extensions_mgr", None)
        if not mgr:
            await ctx.send("Extension manager is not initialized.", ephemeral=True)
            return

        try:
            ext, elapsed_ms = await mgr.reload(module_name, actor_id=ctx.author.id)
            # Re-sync command tree if guild configured
            if hasattr(self.bot, "sync_app_commands"):
                await self.bot.sync_app_commands()
            await ctx.send(f"Reloaded `{ext}` in {elapsed_ms:.1f}ms.", ephemeral=True)
        except Exception as exc:
            await ctx.send(f"Failed to reload `{module_name}`: {exc}", ephemeral=True)

    @system.command(name="load", description="Load a new extension into the bot.")
    async def load_module(self, ctx: commands.Context, module_name: str) -> None:
        await ctx.defer(ephemeral=True)
        mgr = getattr(self.bot, "extensions_mgr", None)
        if not mgr:
            await ctx.send("Extension manager is not initialized.", ephemeral=True)
            return

        try:
            ext = await mgr.load(module_name)
            if hasattr(self.bot, "sync_app_commands"):
                await self.bot.sync_app_commands()
            await ctx.send(f"Loaded `{ext}` successfully.", ephemeral=True)
        except Exception as exc:
            await ctx.send(f"Failed to load `{module_name}`: {exc}", ephemeral=True)

    @system.command(name="unload", description="Unload an active extension from the bot.")
    async def unload_module(self, ctx: commands.Context, module_name: str) -> None:
        await ctx.defer(ephemeral=True)
        mgr = getattr(self.bot, "extensions_mgr", None)
        if not mgr:
            await ctx.send("Extension manager is not initialized.", ephemeral=True)
            return

        try:
            ext = await mgr.unload(module_name)
            if hasattr(self.bot, "sync_app_commands"):
                await self.bot.sync_app_commands()
            await ctx.send(f"Unloaded `{ext}` successfully.", ephemeral=True)
        except Exception as exc:
            await ctx.send(f"Failed to unload `{module_name}`: {exc}", ephemeral=True)

    @system.command(name="modules", description="List all currently loaded modules and their uptimes.")
    async def list_modules(self, ctx: commands.Context) -> None:
        mgr = getattr(self.bot, "extensions_mgr", None)
        if not mgr:
            await ctx.send("Extension manager is not initialized.", ephemeral=True)
            return

        loaded = mgr.list_loaded()
        if not loaded:
            await ctx.send("No extensions are currently recorded by manager.", ephemeral=True)
            return

        lines = [f"`{name}` (uptime: {info['uptime_seconds']}s)" for name, info in loaded.items()]
        await ctx.send("**Active Extensions:**\n" + "\n".join(lines), ephemeral=True)

    @system.command(name="sync", description="Synchronize application slash commands with Discord.")
    async def sync_commands(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)
        if hasattr(self.bot, "sync_app_commands"):
            count = await self.bot.sync_app_commands()
            await ctx.send(f"Successfully synchronized {count} application command(s).", ephemeral=True)
        else:
            await ctx.send("Sync method unavailable.", ephemeral=True)

    @system.command(name="status", description="Inspect bot health, resource usage and database latency.")
    async def system_status(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)
        mem_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
        db = getattr(self.bot, "db", None)
        db_alive = await db.ping() if db else False

        embed = discord.Embed(title="System Status", color=0x00FF88 if db_alive else 0xFF4444)
        embed.add_field(name="Gateway Latency", value=f"{self.bot.latency * 1000:.1f}ms", inline=True)
        embed.add_field(name="Memory Usage", value=f"{mem_mb:.1f} MB", inline=True)
        embed.add_field(name="Database Connection", value="Connected (discord_bot)" if db_alive else "Disconnected", inline=True)
        embed.add_field(name="Voice Clients", value=str(len(self.bot.voice_clients)), inline=True)
        embed.add_field(name="Guilds", value=str(len(self.bot.guilds)), inline=True)

        await ctx.send(embed=embed, ephemeral=True)

    @system.command(name="audit", description="View recent structured system and moderation audit logs.")
    async def view_audit(self, ctx: commands.Context, action: str | None = None, limit: int = 10) -> None:
        await ctx.defer(ephemeral=True)
        audit_repo = getattr(self.bot, "audit_repo", None)
        if not audit_repo:
            await ctx.send("Audit service unavailable.", ephemeral=True)
            return

        events = await audit_repo.list_events(action=action, limit=limit)
        if not events:
            await ctx.send("No audit events recorded matching criteria.", ephemeral=True)
            return

        lines = []
        for ev in events:
            act = ev.get("action_type", "")
            actor = f"<@{ev.get('moderator_user_id')}>"
            target = f"<@{ev.get('target_user_id')}>" if ev.get("target_user_id") else "-"
            dt = (ev.get("created_at") or "")[:19].replace("T", " ")
            lines.append(f"`[{dt}]` **{act}** by {actor} (target: {target})")

        embed = discord.Embed(
            title="System Audit Log",
            description="\n".join(lines),
            color=0x00A2FF,
        )
        await ctx.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(SystemAdmin(bot))
