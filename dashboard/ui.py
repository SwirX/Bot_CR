"""HTML rendering helpers and shared layout for dashboard."""

from __future__ import annotations

import html
import json
from typing import Any

from aiohttp import web


def e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def page(title: str, body: str, user: dict | None = None, active: str = "") -> str:
    nav_items = [
        ("/", "Overview", "overview"),
        ("/members", "Members", "members"),
        ("/server", "Server Explorer", "server"),
        ("/messages", "Messages", "messages"),
        ("/actions", "Actions", "actions"),
        ("/audit", "Audit", "audit"),
    ]
    nav = []
    for href, label, key in nav_items:
        cls = ' class="active"' if key == active else ""
        nav.append(f'<a href="{href}"{cls}>{e(label)}</a>')
    user_html = ""
    if user:
        uname = e(user.get("global_name") or user.get("username") or user.get("id"))
        user_html = f'<span class="user">{uname}</span> <a href="/logout" class="btn small">Logout</a>'
    else:
        user_html = '<a href="/login" class="btn small">Login</a>'
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} - CR2 Dashboard</title>
<style>
:root{{--bg:#0b1020;--panel:#121a33;--panel2:#182244;--text:#e8ecff;--muted:#9fb0d9;--accent:#6ea8fe;--ok:#3ddc97;--warn:#ffcc66;--bad:#ff6b6b;--border:#26345f}}
*{{box-sizing:border-box}} body{{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:linear-gradient(180deg,#0b1020,#0a0f1d);color:var(--text)}}
a{{color:var(--accent);text-decoration:none}} a:hover{{text-decoration:underline}}
.top{{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:14px 18px;border-bottom:1px solid var(--border);background:rgba(10,15,29,.8);position:sticky;top:0;backdrop-filter:blur(8px)}}
.brand{{font-weight:700;letter-spacing:.3px}} .nav{{display:flex;gap:10px;flex-wrap:wrap}} .nav a{{padding:6px 10px;border-radius:8px;color:var(--muted)}} .nav a.active,.nav a:hover{{background:var(--panel2);color:var(--text);text-decoration:none}}
.wrap{{max-width:1280px;margin:0 auto;padding:18px}} .grid{{display:grid;gap:14px}} .cards{{grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}}
.card{{background:var(--panel);border:1px solid var(--border);border-radius:14px;padding:14px}} h1,h2,h3{{margin:0 0 10px}} h1{{font-size:22px}} h2{{font-size:18px}}
.muted{{color:var(--muted)}} .btn{{display:inline-block;background:var(--accent);color:#081022;padding:8px 12px;border-radius:10px;border:none;font-weight:600;cursor:pointer}} .btn.secondary{{background:#2a3a66;color:var(--text)}} .btn.small{{padding:5px 9px;font-size:13px}}
table{{width:100%;border-collapse:collapse}} th,td{{padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;vertical-align:top;font-size:14px}} th{{color:var(--muted);font-weight:600}}
input,select,textarea{{width:100%;background:#0e1530;color:var(--text);border:1px solid var(--border);border-radius:10px;padding:9px}} textarea{{min-height:120px}}
.row{{display:grid;grid-template-columns:1fr 1fr;gap:12px}} .pill{{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;border:1px solid var(--border)}} .ok{{color:#042; background:rgba(61,220,151,.9)}} .warn{{background:rgba(255,204,102,.2);color:#ffd99a}} .bad{{background:rgba(255,107,107,.2);color:#ffb0b0}}
pre{{white-space:pre-wrap;word-break:break-word;background:#0e1530;border:1px solid var(--border);padding:10px;border-radius:10px}} .mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}}
.split{{display:grid;grid-template-columns:320px 1fr;gap:14px}} .list a{{display:block;padding:8px 10px;border-radius:8px;color:var(--text)}} .list a:hover{{background:var(--panel2);text-decoration:none}} .scroll{{max-height:70vh;overflow:auto}}
@media(max-width:900px){{.split,.row{{grid-template-columns:1fr}}}}
</style></head><body>
<div class="top"><div><div class="brand">CR2 Control Center</div><div class="nav">{''.join(nav)}</div></div><div>{user_html}</div></div>
<div class="wrap">{body}</div>
</body></html>"""


def html_response(title: str, body: str, request: web.Request, active: str = "", status: int = 200) -> web.Response:
    user = request.get("user")
    if user is None:
        sess_user = None
        try:
            from dashboard.session import get_session
            sess_user = (get_session(request) or {}).get("user")
        except Exception:
            sess_user = None
        user = sess_user
    return web.Response(text=page(title, body, user=user, active=active), content_type="text/html", status=status)


def json_response(data: Any, status: int = 200) -> web.Response:
    return web.json_response(data, status=status, dumps=lambda x: json.dumps(x, ensure_ascii=False, default=str))
