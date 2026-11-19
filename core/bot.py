"""Core bot implementation with dependency container and error handling."""

from __future__ import annotations

import logging
from typing import Any

import discord
from discord.ext import commands

import config
from data.db import (
    AuditRepository,
    ClubOsReader,
    EventRepository,
    MeetingRepository,
    MemoryCache,
    ModerationRepository,
    SettingsRepository,
    StatsRepository,
    TaskRepository,
    TicketRepository,
    UserRepository,
    db_connection,
)
from KeepAlive import mark_not_ready, mark_ready

LOG = logging.getLogger("bot.core")


class BotCR(commands.Bot):
    """Modular Discord bot with integrated service container and hot-reloading."""

    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.presences = True
        intents.voice_states = True

        super().__init__(
            command_prefix=config.PREFIX,
            intents=intents,
            help_command=None,
        )

        # Service container
        self.cache = MemoryCache()
        self.db = db_connection
        self.users_repo = UserRepository(self.db, self.cache)
        self.stats_repo = StatsRepository(self.db, self.cache)
        self.meetings_repo = MeetingRepository(self.db, self.cache)
        self.mod_repo = ModerationRepository(self.db, self.cache)
        self.tasks_repo = TaskRepository(self.db, self.cache)
        self.events_repo = EventRepository(self.db, self.cache)
        self.tickets_repo = TicketRepository(self.db, self.cache)
        self.settings_repo = SettingsRepository(self.db, self.cache)
        self.club_os_repo = ClubOsReader(self.db, self.cache)
        self.audit_repo = AuditRepository(self.db, self.cache)

    async def setup_hook(self) -> None:
        from core.loader import ExtensionManager

        self.extensions_mgr = ExtensionManager(self)
        await self.extensions_mgr.load_all()

    async def on_ready(self) -> None:
        assert self.user is not None
        LOG.info("Bot logged in as %s (latency: %.1fms)", self.user, self.latency * 1000)
        mark_ready()
        await self.sync_app_commands()

    async def sync_app_commands(self) -> int:
        if config.GUILD_ID:
            guild = discord.Object(id=config.GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
        else:
            synced = await self.tree.sync()
        LOG.info("Synchronized %d application command(s)", len(synced))
        return len(synced)

    async def close(self) -> None:
        mark_not_ready()
        LOG.info("Bot shutting down gracefully...")
        for vc in list(self.voice_clients):
            try:
                await vc.disconnect(force=True)
            except Exception:
                pass
        await super().close()

    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError) -> None:
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingPermissions):
            await ctx.send(f"Permission denied. Required: {', '.join(error.missing_permissions)}")
            return
        if isinstance(error, commands.CommandOnCooldown):
            await ctx.send(f"Cooldown active. Retry in {error.retry_after:.1f}s.")
            return
        LOG.error("Command error in %s: %s", ctx.command, error)
        await ctx.send("An unexpected command error occurred.")

    async def on_application_command_error(
        self,
        interaction: discord.Interaction,
        error: discord.app_commands.AppCommandError,
    ) -> None:
        msg = "An unexpected error occurred while executing the slash command."
        if isinstance(error, discord.app_commands.CommandOnCooldown):
            msg = f"Cooldown active. Retry in {error.retry_after:.1f}s."
        elif isinstance(error, discord.app_commands.MissingPermissions):
            msg = f"Permission denied. Required: {', '.join(error.missing_permissions)}"
        else:
            LOG.error("Slash command error in %s: %s", interaction.command, error)

        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except Exception:
            pass
