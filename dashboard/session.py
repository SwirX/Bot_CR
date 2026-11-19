"""Minimal signed-cookie session helpers (stdlib-only)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from aiohttp import web

COOKIE_NAME = "cr2_session"
DEFAULT_MAX_AGE = 60 * 60 * 24 * 7  # 7 days


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def _sign(secret: str, payload: str) -> str:
    mac = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).digest()
    return _b64url_encode(mac)


def dumps(secret: str, data: dict[str, Any]) -> str:
    body = _b64url_encode(json.dumps(data, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = _sign(secret, body)
    return f"{body}.{sig}"


def loads(secret: str, token: str, max_age: int = DEFAULT_MAX_AGE) -> dict[str, Any] | None:
    if not secret or not token or "." not in token:
        return None
    body, sig = token.rsplit(".", 1)
    expected = _sign(secret, body)
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(_b64url_decode(body).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    ts = data.get("_ts")
    if isinstance(ts, (int, float)) and max_age > 0:
        if time.time() - float(ts) > max_age:
            return None
    return data


def get_session(request: web.Request) -> dict[str, Any]:
    secret = request.app["config"]["session_secret"]
    token = request.cookies.get(COOKIE_NAME, "")
    data = loads(secret, token)
    return data or {}


def set_session(resp: web.StreamResponse, request: web.Request, data: dict[str, Any]) -> None:
    secret = request.app["config"]["session_secret"]
    secure = request.url.scheme == "https" or request.headers.get("X-Forwarded-Proto") == "https"
    payload = dict(data)
    payload["_ts"] = int(time.time())
    resp.set_cookie(
        COOKIE_NAME,
        dumps(secret, payload),
        max_age=DEFAULT_MAX_AGE,
        httponly=True,
        secure=secure,
        samesite="Lax",
        path="/",
    )


def clear_session(resp: web.StreamResponse) -> None:
    resp.del_cookie(COOKIE_NAME, path="/")
