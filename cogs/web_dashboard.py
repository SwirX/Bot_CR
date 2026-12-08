"""Cog that runs the integrated web dashboard/control center."""

from __future__ import annotations

import logging

from aiohttp import web
from discord.ext import commands

import config

LOG = logging.getLogger("bot.dashboard.web")


class WebDashboard(commands.Cog):
    """Starts/stops the aiohttp dashboard server inside the bot process."""

    def __init__(self, bot):
        self.bot = bot
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None

    async def cog_load(self):
        if not getattr(config, "DASHBOARD_ENABLED", False):
            LOG.info("Web dashboard disabled (DASHBOARD_ENABLED=false)")
            return
        if not config.DASHBOARD_SESSION_SECRET:
            # Ephemeral secret allows local/dev startup; sessions reset on restart.
            import secrets
            config.DASHBOARD_SESSION_SECRET = secrets.token_urlsafe(48)
            LOG.warning("DASHBOARD_SESSION_SECRET not set; using ephemeral secret (sessions will reset on restart)")
        try:
            from dashboard.app import create_app

            app = create_app(self.bot)
            self.runner = web.AppRunner(app, access_log=None)
            await self.runner.setup()
            self.site = web.TCPSite(self.runner, config.DASHBOARD_HOST, config.DASHBOARD_PORT)
            await self.site.start()
            LOG.info("Web dashboard listening on http://%s:%s (base %s)", config.DASHBOARD_HOST, config.DASHBOARD_PORT, config.DASHBOARD_BASE_URL)
        except Exception:
            LOG.exception("Failed to start web dashboard")
            self.runner = None
            self.site = None

    async def cog_unload(self):
        try:
            if self.runner:
                await self.runner.cleanup()
        except Exception:
            LOG.exception("Failed to stop web dashboard")
        finally:
            self.runner = None
            self.site = None

    @commands.Cog.listener()
    async def on_ready(self):
        # If cog loaded before loop readiness in some edge case, ensure started.
        if getattr(config, "DASHBOARD_ENABLED", False) and config.DASHBOARD_SESSION_SECRET and self.runner is None:
            await self.cog_load()


async def setup(bot):
    await bot.add_cog(WebDashboard(bot))
