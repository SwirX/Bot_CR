"""aiohttp application factory for the integrated dashboard."""

from __future__ import annotations

import logging

from aiohttp import web

import config
from dashboard.cache import TTLCache
from dashboard.routes import setup_routes

LOG = logging.getLogger("bot.dashboard.web")


@web.middleware
async def error_middleware(request: web.Request, handler):
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        LOG.exception("Dashboard request failed: %s %s", request.method, request.path)
        return web.json_response({"ok": False, "error": type(exc).__name__, "detail": str(exc)}, status=500)


def create_app(bot) -> web.Application:
    import warnings

    app = web.Application(middlewares=[error_middleware])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=getattr(web, "NotAppKeyWarning", UserWarning))
        app["bot"] = bot
        app["config"] = {
            "session_secret": config.DASHBOARD_SESSION_SECRET,
            "base_url": config.DASHBOARD_BASE_URL,
        }
        app["cache"] = TTLCache(ttl_seconds=getattr(config, "DASHBOARD_CACHE_TTL_SECONDS", 60))
    setup_routes(app)
    return app
