"""Dynamic extension manager supporting hot-reload without bot restarts."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

from discord.ext import commands

import config

LOG = logging.getLogger("bot.loader")


class ExtensionManager:
    """Manages discoverable extensions with hot-reloading capability."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self._modules_dir = config.BASE_DIR / "modules"
        self._loaded_at: dict[str, float] = {}

    def _resolve_extension_name(self, name: str) -> str:
        clean = name.strip().replace("/", ".").replace("\\", ".")
        if clean.endswith(".py"):
            clean = clean[:-3]
        if not clean.startswith("modules.") and not clean.startswith("cogs."):
            clean = f"modules.{clean}"
        return clean

    async def load(self, name: str) -> str:
        ext = self._resolve_extension_name(name)
        if ext in self.bot.extensions:
            return ext
        await self.bot.load_extension(ext)
        self._loaded_at[ext] = time.time()
        LOG.info("Loaded extension: %s", ext)
        return ext

    async def unload(self, name: str) -> str:
        ext = self._resolve_extension_name(name)
        await self.bot.unload_extension(ext)
        self._loaded_at.pop(ext, None)
        LOG.info("Unloaded extension: %s", ext)
        return ext

    async def reload(self, name: str, actor_id: str | int = "system") -> tuple[str, float]:
        ext = self._resolve_extension_name(name)
        was_loaded = ext in self.bot.extensions
        start = time.perf_counter()
        audit_repo = getattr(self.bot, "audit_repo", None)

        try:
            await self.bot.reload_extension(ext)
            self._loaded_at[ext] = time.time()
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            LOG.info("Reloaded extension %s in %.2fms", ext, elapsed_ms)
            if audit_repo:
                await audit_repo.log_event(
                    actor_id=actor_id,
                    action="module_reload",
                    target=ext,
                    result="success",
                    metadata={"elapsed_ms": round(elapsed_ms, 2)},
                )
            return ext, elapsed_ms
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            LOG.error("Failed to reload extension %s: %s", ext, exc)
            if audit_repo:
                await audit_repo.log_event(
                    actor_id=actor_id,
                    action="module_reload",
                    target=ext,
                    result="failed",
                    metadata={"elapsed_ms": round(elapsed_ms, 2)},
                    failure_reason=str(exc)[:200],
                )
            if was_loaded and ext not in self.bot.extensions:
                LOG.warning("Extension %s was left unloaded after failed reload. Attempting recovery...", ext)
                try:
                    await self.bot.load_extension(ext)
                    LOG.info("Recovered extension %s successfully", ext)
                except Exception as rec_exc:
                    LOG.error("Failed to recover extension %s: %s", ext, rec_exc)
            raise

    async def load_all(self) -> list[str]:
        loaded = []
        if not self._modules_dir.exists():
            return loaded

        # Discover top-level modules or packages inside modules/
        for item in sorted(self._modules_dir.iterdir()):
            if item.name.startswith(("_", ".")):
                continue

            ext_name = None
            if item.is_file() and item.suffix == ".py":
                ext_name = f"modules.{item.stem}"
            elif item.is_dir() and (item / "__init__.py").exists():
                ext_name = f"modules.{item.name}"

            if ext_name:
                try:
                    await self.load(ext_name)
                    loaded.append(ext_name)
                except Exception as exc:
                    LOG.error("Failed to load module %s: %s", ext_name, exc)

        return loaded

    def list_loaded(self) -> dict[str, dict[str, Any]]:
        now = time.time()
        return {
            ext: {
                "loaded_at": self._loaded_at.get(ext, 0.0),
                "uptime_seconds": round(now - self._loaded_at.get(ext, now), 1),
            }
            for ext in sorted(self.bot.extensions.keys())
        }
