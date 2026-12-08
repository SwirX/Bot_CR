"""Integrated aiohttp web dashboard cog for Bot_CR."""

from __future__ import annotations

import logging
import secrets
from aiohttp import web
from discord.ext import commands

import config

LOG = logging.getLogger("bot.dashboard.module")


class DashboardModule(commands.Cog):
    """Lifecycle manager for the integrated web dashboard."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None

    async def cog_load(self) -> None:
        if not getattr(config, "DASHBOARD_ENABLED", True):
            LOG.info("Web dashboard is disabled via config")
            return

        if not getattr(config, "DASHBOARD_SESSION_SECRET", None):
            config.DASHBOARD_SESSION_SECRET = secrets.token_urlsafe(48)

        # Feed the dashboard realtime cache from the bot's gateway connection.
        try:
            from dashboard.gateway import register as register_gateway
            register_gateway(self.bot)
        except Exception as exc:
            LOG.warning("Dashboard gateway listeners failed to register: %s", exc)

        try:
            from dashboard.app import create_app

            app = create_app(self.bot)
            self.runner = web.AppRunner(app, access_log=None)
            await self.runner.setup()

            host = getattr(config, "DASHBOARD_HOST", "127.0.0.1")
            port = int(getattr(config, "DASHBOARD_PORT", 8081))
            self.site = web.TCPSite(self.runner, host, port)
            await self.site.start()
            LOG.info("Dashboard active on http://%s:%s", host, port)
        except Exception as exc:
            LOG.exception("Failed to start web dashboard: %s", exc)
            self.runner = None
            self.site = None

    async def cog_unload(self) -> None:
        if self.runner:
            try:
                await self.runner.cleanup()
                LOG.info("Dashboard server cleaned up")
            except Exception as exc:
                LOG.warning("Dashboard cleanup error: %s", exc)
        self.runner = None
        self.site = None


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(DashboardModule(bot))
