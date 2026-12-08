"""Discord OAuth2 and staff authorization for the dashboard."""

from __future__ import annotations

import secrets
import urllib.parse
from typing import Any

import aiohttp
from aiohttp import web

import config
from core.perms import is_bot_admin
from dashboard.session import clear_session, get_session, set_session

DISCORD_API = "https://discord.com/api/v10"
AUTHORIZE_URL = "https://discord.com/oauth2/authorize"
TOKEN_URL = "https://discord.com/api/oauth2/token"


def _oauth_ready() -> bool:
    return bool(config.DISCORD_OAUTH_CLIENT_ID and config.DISCORD_OAUTH_CLIENT_SECRET and config.DASHBOARD_BASE_URL)


def _redirect_uri() -> str:
    return f"{config.DASHBOARD_BASE_URL}/auth/callback"


async def get_current_user(request: web.Request) -> dict[str, Any] | None:
    sess = get_session(request)
    user = sess.get("user")
    return user if isinstance(user, dict) and user.get("id") else None


async def is_staff_user(bot, user_id: int) -> tuple[bool, str]:
    """Return (allowed, reason).

    Dashboard access is intentionally narrow: the bot operator(s) listed in
    BOT_ADMIN_USER_IDS and members holding the Archon role. Everyone else is
    denied, even if they are administrators or bureau officers.
    """
    if not config.GUILD_ID:
        return False, "GUILD_ID is not configured; cannot verify staff membership."
    guild = bot.get_guild(config.GUILD_ID)
    if guild is None:
        try:
            guild = await bot.fetch_guild(config.GUILD_ID)
        except Exception:
            guild = None
    if guild is None:
        return False, "Bot is not in the configured guild."

    member = guild.get_member(user_id)
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except Exception:
            member = None
    if member is None:
        return False, "You are not a member of this server."

    if user_id in config.BOT_ADMIN_USER_IDS:
        return True, "operator"

    try:
        from core.perms import _has_matching_role
        role_names = {r.name for r in member.roles}
        if _has_matching_role(role_names, {getattr(config, "ROLE_ARCHON", "Archon")}):
            return True, "archon"
    except Exception:
        pass
    return False, "Access is limited to the bot operator and Archons."


async def require_staff_http(request):
    """Resolve and verify the dashboard user for an aiohttp request."""
    user = await get_current_user(request)
    if not user:
        nxt = urllib.parse.quote(str(request.rel_url))
        raise web.HTTPFound(location=f"/login?next={nxt}")
    allowed, reason = await is_staff_user(request.app["bot"], int(user["id"]))
    if not allowed:
        raise web.HTTPForbidden(text=f"Access denied: {reason}")
    user = {**user, "is_staff": True, "staff_reason": reason}
    request["user"] = user
    return user


def require_staff(handler):
    async def wrapper(request: web.Request):
        user = await get_current_user(request)
        if not user:
            nxt = urllib.parse.quote(str(request.rel_url))
            raise web.HTTPFound(location=f"/login?next={nxt}")
        if not user.get("is_staff"):
            # Re-check in case roles changed.
            allowed, reason = await is_staff_user(request.app["bot"], int(user["id"]))
            if not allowed:
                raise web.HTTPForbidden(text=f"Access denied: {reason}")
            sess = get_session(request)
            sess["user"] = {**user, "is_staff": True, "staff_reason": reason}
            resp = web.Response(text="")  # placeholder not used
            # Update by proceeding; caller sets session on final response where possible.
            request["session_update"] = sess
        request["user"] = user
        return await handler(request)

    return wrapper


async def login(request: web.Request) -> web.StreamResponse:
    if not _oauth_ready():
        return web.Response(
            status=503,
            text=(
                "Dashboard OAuth is not configured. Set DISCORD_OAUTH_CLIENT_ID, "
                "DISCORD_OAUTH_CLIENT_SECRET, DASHBOARD_SESSION_SECRET and DASHBOARD_BASE_URL, "
                "and register redirect URI /auth/callback in the Discord developer portal."
            ),
            content_type="text/plain",
        )
    if not config.DASHBOARD_SESSION_SECRET:
        return web.Response(status=503, text="DASHBOARD_SESSION_SECRET is not configured.", content_type="text/plain")

    state = secrets.token_urlsafe(24)
    nxt = request.query.get("next", "/")
    if not nxt.startswith("/"):
        nxt = "/"
    sess = get_session(request)
    sess["oauth_state"] = state
    sess["oauth_next"] = nxt
    params = {
        "client_id": config.DISCORD_OAUTH_CLIENT_ID,
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": "identify guilds.members.read",
        "state": state,
        "prompt": "consent",
    }
    url = AUTHORIZE_URL + "?" + urllib.parse.urlencode(params)
    resp = web.HTTPFound(location=url)
    set_session(resp, request, sess)
    return resp


async def callback(request: web.Request) -> web.StreamResponse:
    if not _oauth_ready() or not config.DASHBOARD_SESSION_SECRET:
        return web.Response(status=503, text="OAuth not configured.", content_type="text/plain")
    error = request.query.get("error")
    if error:
        return web.Response(status=400, text=f"OAuth error: {error}", content_type="text/plain")
    code = request.query.get("code")
    state = request.query.get("state")
    sess = get_session(request)
    if not code or not state or state != sess.get("oauth_state"):
        return web.Response(status=400, text="Invalid OAuth state.", content_type="text/plain")

    data = {
        "client_id": config.DISCORD_OAUTH_CLIENT_ID,
        "client_secret": config.DISCORD_OAUTH_CLIENT_SECRET,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": _redirect_uri(),
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    try:
        async with aiohttp.ClientSession() as client:
            async with client.post(TOKEN_URL, data=data, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status != 200:
                    body = await resp.text()
                    return web.Response(status=400, text=f"Token exchange failed: {resp.status}", content_type="text/plain")
                token = await resp.json()
            access = token.get("access_token")
            if not access:
                return web.Response(status=400, text="Missing access token.", content_type="text/plain")
            async with client.get(
                f"{DISCORD_API}/users/@me",
                headers={"Authorization": f"Bearer {access}"},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    return web.Response(status=400, text="Failed to fetch Discord user.", content_type="text/plain")
                me = await resp.json()
    except Exception as exc:
        return web.Response(status=502, text=f"OAuth request failed: {type(exc).__name__}", content_type="text/plain")

    user_id = int(me.get("id", "0") or 0)
    allowed, reason = await is_staff_user(request.app["bot"], user_id)
    if not allowed:
        resp = web.Response(status=403, text=f"Access denied: {reason}", content_type="text/plain")
        clear_session(resp)
        return resp

    nxt = sess.get("oauth_next") or "/"
    if not isinstance(nxt, str) or not nxt.startswith("/"):
        nxt = "/"
    user = {
        "id": str(user_id),
        "username": me.get("username"),
        "global_name": me.get("global_name"),
        "avatar": me.get("avatar"),
        "is_staff": True,
        "staff_reason": reason,
    }
    out = {"user": user}
    resp = web.HTTPFound(location=nxt)
    set_session(resp, request, out)
    return resp


async def logout(request: web.Request) -> web.StreamResponse:
    resp = web.HTTPFound(location="/login")
    clear_session(resp)
    return resp
