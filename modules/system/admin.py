"""Administrative slash commands for hot-reload, status, and command sync."""

from __future__ import annotations

import asyncio
import logging
import os
import resource
import subprocess
from typing import Literal

import discord
from discord.ext import commands

from cogs._perms import is_bot_admin
from cogs.bot_admin import (
    ROOT,
    BotUpdateView,
    _START,
    _fmt_uptime,
    _git_head,
    _git_pull,
    _git_update_log,
    _git_update_state,
    _relaunch,
    _write_ack,
)
from core.perms import require_admin

LOG = logging.getLogger("bot.system.admin")


def _git_commit_message() -> str:
    """Return the current HEAD subject line, or 'unknown'."""
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), "log", "-1", "--format=%s"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001 - status should never raise
        return "unknown"


class SystemAdmin(commands.Cog):
    """System commands for runtime bot management and zero-downtime hot-reload."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="system", description="Bot administration and runtime control.")
    @require_admin()
    async def system(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send(
                "Specify a subcommand: reload, load, unload, modules, sync, status, update, audit.",
                ephemeral=True,
            )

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
        head = await asyncio.to_thread(_git_head)
        commit_message = await asyncio.to_thread(_git_commit_message)

        embed = discord.Embed(title="System Status", color=0x00FF88 if db_alive else 0xFF4444)
        embed.add_field(name="Gateway Latency", value=f"{self.bot.latency * 1000:.1f}ms", inline=True)
        embed.add_field(name="Memory Usage", value=f"{mem_mb:.1f} MB", inline=True)
        embed.add_field(name="Database Connection", value="Connected (discord_bot)" if db_alive else "Disconnected", inline=True)
        embed.add_field(name="Voice Clients", value=str(len(self.bot.voice_clients)), inline=True)
        embed.add_field(name="Guilds", value=str(len(self.bot.guilds)), inline=True)
        embed.add_field(name="Uptime", value=_fmt_uptime(int(__import__("time").monotonic() - _START)), inline=True)
        embed.add_field(name="Build", value=f"`{head}`", inline=True)
        embed.add_field(name="Commit", value=commit_message[:1024] or "unknown", inline=False)

        behind, ahead, remote, check_err = await asyncio.to_thread(_git_update_state)
        view = None
        if check_err:
            embed.add_field(name="Update", value=f"❓ {check_err}", inline=False)
        elif behind is None:
            embed.add_field(name="Update", value="❓ Could not check updates.", inline=False)
        elif behind == 0:
            if ahead:
                embed.add_field(
                    name="Update",
                    value=f"🧭 Running {ahead} commit(s) ahead of `origin/nightly` — no update needed.",
                    inline=False,
                )
            else:
                embed.add_field(name="Update", value=f"✅ Up to date with `nightly@{remote}`.", inline=False)
        elif ahead:
            embed.add_field(
                name="Update",
                value="⚠️ Diverged from `origin/nightly` — a fast-forward update isn't possible; rebuild/deploy manually.",
                inline=False,
            )
        else:
            preview = "\n".join(f"`{line}`" for line in await asyncio.to_thread(_git_update_log, 3))
            embed.add_field(
                name="Update",
                value=(
                    f"⬆️ **{behind} commit(s) behind** `nightly@{remote}`\n"
                    f"New in nightly:\n{preview or '`(no details)`'}"
                ),
                inline=False,
            )
            if ctx.guild is not None and is_bot_admin(ctx.author):
                view = BotUpdateView(behind, remote, embed)

        await ctx.send(embed=embed, view=view, ephemeral=True)

    @system.command(name="update", description="Pull the latest nightly from GitHub and restart the bot.")
    async def system_update(self, ctx: commands.Context) -> None:
        if ctx.guild is None:
            await ctx.send("⛔ Run this inside the server.", ephemeral=True)
            return
        if not is_bot_admin(ctx.author):
            await ctx.send("⛔ Bot admins only.", ephemeral=True)
            return
        await ctx.defer(ephemeral=True)
        ok, info = await asyncio.to_thread(_git_pull)
        if not ok:
            await ctx.send(f"⚠️ Pull failed:\n```{info}```", ephemeral=True)
            return
        await ctx.send(f"✅ `{info}` — restarting…", ephemeral=True)
        LOG.info("Update applied by %s via /system update: %s", ctx.author, info)
        _write_ack(ctx.guild.id, ctx.channel.id, str(ctx.author), after_update=True)
        _relaunch()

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
