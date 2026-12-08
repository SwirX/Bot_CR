"""Bot_CR modern entrypoint with modular architecture and hot-reload support."""

import asyncio
import fcntl
import logging
import os
import signal
import sys
from typing import Any

import discord

import config
from core.bot import BotCR
from data.db.connection import db_connection
from KeepAlive import keep_alive, mark_not_ready, mark_ready

LOG = logging.getLogger("bot")
_LOCK_FILE = None


def acquire_process_lock() -> Any:
    """Enforce single-instance execution via host filesystem lock."""
    global _LOCK_FILE
    lock_path = "/tmp/bot_cr.lock"
    try:
        f = open(lock_path, "w")
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        f.write(f"{os.getpid()}\n")
        f.flush()
        _LOCK_FILE = f
        return f
    except (BlockingIOError, OSError):
        LOG.critical(
            "DUPLICATE INSTANCE BLOCKED: Another Bot_CR process is already running on this host "
            "(lock held on %s). Terminating to prevent multi-instance conflicts.",
            lock_path,
        )
        sys.exit(1)


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


async def main() -> None:
    configure_logging()
    acquire_process_lock()
    keep_alive()

    # Fail-closed check for production service_identity mode
    if getattr(config, "APPWRITE_AUTH_TYPE", "").lower().strip() == "service_identity":
        if not getattr(config, "APPWRITE_SERVICE_PASSWORD", "") and not getattr(config, "APPWRITE_SERVICE_SESSION_TOKEN", ""):
            LOG.critical(
                "FAIL CLOSED: APPWRITE_AUTH_TYPE is 'service_identity' but APPWRITE_SERVICE_PASSWORD is not configured. "
                "Refusing to boot production bot without service identity credentials. "
                "Administrative API-key fallback is strictly prohibited."
            )
            sys.exit(1)

    # Database connectivity verification with exponential backoff
    LOG.info("Connecting to database '%s' at %s...", config.APPWRITE_DATABASE_ID, config.APPWRITE_ENDPOINT)
    connected = False
    for attempt in range(1, 6):
        try:
            connected = await db_connection.ping()
            if connected:
                LOG.info("Database connectivity established (attempt %d/5)", attempt)
                break
        except Exception as exc:
            wait_s = 2 ** attempt
            LOG.warning("Database connection failed (attempt %d/5): %s - retrying in %ds", attempt, exc, wait_s)
            await asyncio.sleep(wait_s)

    if not connected:
        LOG.critical("Appwrite database is unavailable after 5 attempts. Refusing to boot with dead store.")
        sys.exit(1)

    bot = BotCR()

    # Graceful shutdown handler
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        def _on_signal(name=sig.name):
            LOG.info("Signal received (%s) - initiating shutdown", name)
            asyncio.create_task(bot.close())

        try:
            loop.add_signal_handler(sig, _on_signal)
        except NotImplementedError:
            pass

    async with bot:
        await bot.start(config.BOT_TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
