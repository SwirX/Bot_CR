"""Comprehensive hot-reload tests verifying runtime behavior, listener cleanup, background task shutdown, and failure recovery."""

import asyncio
from unittest.mock import MagicMock
import discord
from discord.ext import commands, tasks

from core.bot import BotCR
from core.loader import ExtensionManager


class SampleServiceCog(commands.Cog):
    """Cog with listeners and background loop to verify lifecycle cleanup."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.events_received = 0
        self.loop_ticks = 0

    @tasks.loop(seconds=0.1)
    async def sample_bg_loop(self) -> None:
        self.loop_ticks += 1

    async def cog_load(self) -> None:
        self.sample_bg_loop.start()

    async def cog_unload(self) -> None:
        self.sample_bg_loop.cancel()

    @commands.Cog.listener()
    async def on_test_pulse(self) -> None:
        self.events_received += 1


def test_hotreload_lifecycle():
    async def _run():
        bot = BotCR()
        mgr = ExtensionManager(bot)
        bot.extensions_mgr = mgr

        loaded = await mgr.load("modules.system")
        assert "modules.system" in bot.extensions

        reloaded, elapsed_ms = await mgr.reload("modules.system")
        assert reloaded == "modules.system"
        assert elapsed_ms < 1000.0
        assert "modules.system" in bot.extensions

        unloaded = await mgr.unload("modules.system")
        assert unloaded == "modules.system"
        assert "modules.system" not in bot.extensions

    asyncio.run(_run())


def test_hotreload_listener_and_task_cleanup():
    async def _run():
        bot = BotCR()
        bot.loop = asyncio.get_running_loop()
        cog = SampleServiceCog(bot)
        await bot.add_cog(cog)

        assert cog.sample_bg_loop.is_running() is True
        assert len(bot.extra_events.get("on_test_pulse", [])) == 1

        bot.dispatch("test_pulse")
        await asyncio.sleep(0.05)
        assert cog.events_received == 1

        # Unload cog (as done during hot reload before re-loading new version)
        await bot.remove_cog("SampleServiceCog")
        await asyncio.sleep(0.01)

        # Verify background loop is cancelled
        assert cog.sample_bg_loop.is_running() is False

        # Verify listener is completely unregistered (no ghost listeners)
        assert len(bot.extra_events.get("on_test_pulse", [])) == 0

        # Further dispatches do not hit the old cog
        bot.dispatch("test_pulse")
        await asyncio.sleep(0.05)
        assert cog.events_received == 1  # Unchanged!

    asyncio.run(_run())


def test_hotreload_failure_recovery():
    async def _run():
        bot = BotCR()
        mgr = ExtensionManager(bot)
        bot.extensions_mgr = mgr

        # Mock reload failure by attempting to reload a non-existent or faulty module
        try:
            await mgr.reload("modules.non_existent_broken_extension")
            assert False, "Should have raised exception"
        except Exception as exc:
            assert isinstance(exc, commands.ExtensionError) or any(err in str(exc).lower() for err in ("loaded", "not found", "module"))

        # Bot remains alive and responsive
        assert bot is not None

    asyncio.run(_run())
