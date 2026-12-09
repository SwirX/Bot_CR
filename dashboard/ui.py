"""HTML rendering helpers and shared layout for dashboard."""

from __future__ import annotations

import html
import json
from typing import Any

from aiohttp import web

# Inline SVG icon set used for dashboard chrome. Emojis that are real message
# content (reactions, the emoji picker) are left untouched.
ICONS = {
    "home": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3 2 12h3v9h6v-6h2v6h6v-9h3L12 3z"/></svg>',
    "users": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M16 11c1.66 0 3-1.34 3-3s-1.34-3-3-3-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 3-1.34 3-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5C15 14.17 10.33 13 8 13zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>',
    "compass": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm3.5 6.5-2.1 5.4-5.4 2.1 2.1-5.4 5.4-2.1z"/></svg>',
    "chat": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20 2H4a2 2 0 0 0-2 2v18l4-4h14a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2z"/></svg>',
    "tag": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="m21.4 11.6-9-9A2 2 0 0 0 11 2H4a2 2 0 0 0-2 2v7c0 .5.2 1 .6 1.4l9 9a2 2 0 0 0 2.8 0l7-7a2 2 0 0 0 0-2.8zM6.5 8A1.5 1.5 0 1 1 8 6.5 1.5 1.5 0 0 1 6.5 8z"/></svg>',
    "hash": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M9 3 8 9H3v2h4.7l-.8 4H3v2h3.7L6 21h2l.7-4h4L12 21h2l.7-4H19v-2h-4l.8-4H21V9h-5l1-6h-2l-1 6h-4l1-6H9zm.3 8h4l-.8 4h-4l.8-4z"/></svg>',
    "mail": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2zm0 4-8 5-8-5V6l8 5 8-5v2z"/></svg>',
    "zap": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M13 2 3 14h7l-1 8 10-12h-7l1-8z"/></svg>',
    "bot": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a1 1 0 0 1 1 1v2h4a3 3 0 0 1 3 3v3h1a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2h-1v1a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-1H3a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h1V8a3 3 0 0 1 3-3h4V3a1 1 0 0 1 1-1zM8 9a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm8 0a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm-7 7h6a3 3 0 0 0-6 0z"/></svg>',
    "keyboard": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20 5H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2zM11 8h2v2h-2V8zM7 8h2v2H7V8zm-4 0h2v2H3V8zm0 4h2v2H3v-2zm4 0h2v2H7v-2zm4 0h2v2h-2v-2zm4 0h2v2h-2v-2zm4 0h2v2h-2v-2zm0-4h2v2h-2V8zM8 16h8v2H8v-2zm-5 0h4v2H3v-2zm14 0h4v2h-4v-2z"/></svg>',
    "scroll": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 2a4 4 0 0 0-4 4v1h3v12a3 3 0 0 0 3 3h12a2 2 0 0 0 2-2V6h-3V4a2 2 0 0 0-2-2H6zm0 2h11v2H8a2 2 0 0 1-2-2zM8 9h9v2H8V9zm0 4h9v2H8v-2zm0 4h6v2H8v-2z"/></svg>',
    "logout": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h5v-2H5V5h5V3zm7.2 5.4L15.8 9.8 18 12H9v2h9l-2.2 2.2 1.4 1.4L22 12l-4.8-4.6z"/></svg>',
    "refresh": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.65 6.35A8 8 0 1 0 20 12h-2a6 6 0 1 1-1.76-4.24L13 11h7V4l-2.35 2.35z"/></svg>',
    "plus": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/></svg>',
    "smile": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zM8.5 8a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm7 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zM12 18a5.5 5.5 0 0 1-4.9-3h9.8a5.5 5.5 0 0 1-4.9 3z"/></svg>',
    "send": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="m2 21 21-9L2 3v7l15 2-15 2v7z"/></svg>',
    "reply": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M10 9V5l-7 7 7 7v-4.1c5 0 8.5 1.6 11 5.1-1-5-4-10-11-11z"/></svg>',
    "more": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm6 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm6 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4z"/></svg>',
    "edit": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M3 17.25V21h3.75L17.8 9.94l-3.75-3.75L3 17.25zM20.7 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z"/></svg>',
    "trash": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 19a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z"/></svg>',
    "pin": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M16 3l5 5-3 1-4 4 1 6-2 2-4-6-6-4 2-2 6 1 4-4 1-3z"/></svg>',
    "copy": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M16 1H4a2 2 0 0 0-2 2v14h2V3h12V1zm3 4H8a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2z"/></svg>',
    "id": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2zM9 8a2 2 0 1 1 0 4 2 2 0 0 1 0-4zm4 8H5a4 4 0 0 1 8 0zm6-2h-4v-2h4v2zm0-4h-4V8h4v2z"/></svg>',
    "user": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10zm0 2c-4 0-8 2-8 5v3h16v-3c0-3-4-5-8-5z"/></svg>',
    "link": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M10.6 13.4a1 1 0 0 1 0-1.4l1.4-1.4a1 1 0 0 1 1.4 1.4l-1.4 1.4a1 1 0 0 1-1.4 0zM7.8 18.2a4 4 0 0 1-2.8-6.8l2-2 1.4 1.4-2 2a2 2 0 0 0 2.8 2.8l2-2 1.4 1.4-2 2a4 4 0 0 1-2.8 1.2zm8.4-8.4-1.4-1.4 2-2a2 2 0 0 0-2.8-2.8l-2 2-1.4-1.4 2-2a4 4 0 0 1 5.6 5.6l-2 2zM8.4 15.6l7.2-7.2 1.4 1.4-7.2 7.2-1.4-1.4z"/></svg>',
    "mic-off": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M3 3 21 21l-1.4 1.4-5-5A5 5 0 0 1 7 13v-2h2v2a3 3 0 0 0 4.8 2.4l-1.4-1.4A1 1 0 0 1 11 13V9.8L3.6 2.4 5 1l.6.6L3 3zm13-1a3 3 0 0 1 3 3v5.1l-2-2V5a1 1 0 0 0-2 0v4.1L7 2V5a5 5 0 0 0 5 5c.3 0 .7 0 1-.1v2A7 7 0 0 1 5 11V9H3v2a9 9 0 0 0 7 8.9V21H7v2h10v-2h-3v-1.1A9 9 0 0 0 20 13h-2a7 7 0 0 1-4 6.3V17a5 5 0 0 0 5-5V5a3 3 0 0 1 3-3z" transform="translate(-1)"/></svg>',
    "headset-off": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M3 3 21 21l-1.4 1.4-3-3A9 9 0 0 1 13 21v-2a7 7 0 0 0 3-1.3L14.7 16A5 5 0 0 1 12 17a5 5 0 0 1-5-5v-2a7 7 0 0 1 .4-2.3L3.6 2.4 5 1l.6.6L3 3zm14-2a4 4 0 0 1 4 4v5a4 4 0 0 1-1 2.6L9.4 6.6A4 4 0 0 1 17 1zm-9 3.6A5 5 0 0 0 7 10v2a5 5 0 0 0 5 5c.7 0 1.4-.15 2-.4l-1.6-1.6A3 3 0 0 1 9 12v-2c0-.3 0-.6.1-.9L7 6.6zM3 15h2a1 1 0 0 0 1-1v-2H3v3zm16-3h3v3h-2a1 1 0 0 1-1-1v-2z"/></svg>',
    "video": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17 10.5V7a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3.5l4 4v-11l-4 4z"/></svg>',
    "check": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4L9 16.2z"/></svg>',
}

NAV_ITEMS = [
    ("/", "Overview", "overview", "home"),
    ("/members", "Members", "members", "users"),
    ("/server", "Server", "server", "compass"),
    ("/server-view", "Server View", "serverview", "chat"),
    ("/roles", "Roles", "roles", "tag"),
    ("/channels", "Channels", "channels", "hash"),
    ("/messages", "Messages", "messages", "mail"),
    ("/dm-view", "Direct Messages", "dms", "reply"),
    ("/actions", "Actions", "actions", "zap"),
    ("/bot", "Bot Control", "bot", "bot"),
    ("/commands", "Commands", "commands", "keyboard"),
    ("/audit", "Audit", "audit", "scroll"),
]


def e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def icon(name: str, cls: str = "icon") -> str:
    return f'<span class="{cls}">{ICONS.get(name, "")}</span>'


PAGE_CSS = """
:root{--bg:#313338;--bg2:#2b2d31;--bg3:#1e1f22;--bg4:#232428;--panel:#2b2d31;--panel2:#383a40;--text:#dbdee1;--text-bright:#f2f3f5;--muted:#b5bac1;--faint:#949ba4;--accent:#5865f2;--accent2:#4752c4;--ok:#23a55a;--warn:#f0b232;--bad:#f23f43;--border:#1e1f22;--line:#3f4147;--input:#1e1f22;--hover:#35373c;--active:#404249;--radius:10px;--radius-sm:6px}
[hidden]{display:none !important}
*{box-sizing:border-box} html,body{margin:0;height:100%} body{font-family:"gg sans","Noto Sans","Helvetica Neue",Helvetica,Arial,sans-serif;background:var(--bg);color:var(--text);overflow:hidden}
a{color:#00a8fc;text-decoration:none} a:hover{text-decoration:underline}
.icon svg{width:20px;height:20px;display:block}
.rail .nav-ic svg{width:20px;height:20px;display:block}
.rail .srv-ic svg{width:22px;height:22px;display:block}
.rail .rail-logout svg{width:18px;height:18px;display:block}
.rail-user svg{width:18px;height:18px}
.iconbtn svg{width:18px;height:18px;display:block}
.ni svg{width:20px;height:20px;display:block}
.app{display:flex;height:100vh;overflow:hidden}
.rail{width:72px;flex:0 0 72px;background:#1e1f22;display:flex;flex-direction:column;align-items:center;gap:8px;padding:10px 0;overflow-y:auto;scrollbar-width:none}
.rail::-webkit-scrollbar{display:none}
.rail .rail-sep{height:2px;width:32px;background:#35373c;border-radius:2px;flex:0 0 auto}
.rail .srv-ic{width:48px;height:48px;border-radius:16px;background:#313338;display:flex;align-items:center;justify-content:center;color:#f2f3f5;font-weight:700;font-size:15px;overflow:hidden;transition:border-radius .15s,background .15s;flex:0 0 auto;text-decoration:none}
.rail .srv-ic img{width:100%;height:100%;object-fit:cover}
.rail .srv-ic:hover,.rail .srv-ic.active{background:#5865f2;color:#fff;border-radius:12px}
.rail .nav-ic{width:48px;height:48px;border-radius:16px;background:#313338;display:flex;align-items:center;justify-content:center;color:#dbdee1;text-decoration:none;transition:border-radius .15s,background .15s;position:relative;flex:0 0 auto}
.rail .nav-ic:hover{background:#5865f2;border-radius:12px;color:#fff}
.rail .nav-ic.active{background:#5865f2;border-radius:12px;color:#fff}
.rail .nav-ic.active:before{content:'';position:absolute;left:-12px;top:50%;transform:translateY(-50%);width:4px;height:24px;border-radius:0 4px 4px 0;background:#fff}
.rail .rail-spacer{flex:1 1 auto;min-height:8px}
.rail .rail-user{width:36px;height:36px;border-radius:50%;background:#5865f2;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:13px;text-decoration:none;flex:0 0 auto;overflow:hidden}
.rail .rail-user img{width:100%;height:100%;object-fit:cover}
.rail .rail-logout{border-radius:16px}
.sidebar{width:240px;flex:0 0 240px;background:var(--bg2);display:flex;flex-direction:column;min-height:0;height:100vh;position:sticky;top:0}
.sb-head{padding:0 16px;height:48px;display:flex;align-items:center;flex:0 0 auto;border-bottom:1px solid #1f2023;box-shadow:0 1px 0 rgba(0,0,0,.2)}
.brand{font-weight:700;font-size:15px;color:var(--text-bright);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.nav{padding:8px;display:flex;flex-direction:column;gap:2px;overflow-y:auto;flex:1 1 auto;min-height:0}
.nav a{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:var(--radius-sm);color:var(--muted);font-size:15px;font-weight:500;line-height:20px}
.nav a:hover{background:var(--hover);color:var(--text);text-decoration:none} .nav a.active{background:var(--active);color:var(--text-bright)}
.ni{width:20px;height:20px;display:inline-flex;align-items:center;justify-content:center;flex:0 0 20px}
.sb-foot{flex:0 0 auto;padding:8px;background:var(--bg4)}
.userbox{display:flex;align-items:center;gap:8px;padding:2px;border-radius:var(--radius-sm)} .uav{width:32px;height:32px;border-radius:50%;background:#5865f2;object-fit:cover;flex:0 0 32px} .uav.ph{display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;color:#fff}
.uinfo{flex:1;min-width:0} .uname{font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--text-bright)} .usub{font-size:11px;color:var(--muted)}
.iconbtn{background:transparent;border:none;color:var(--muted);cursor:pointer;padding:6px;border-radius:var(--radius-sm);font-size:16px;line-height:1;display:inline-flex;align-items:center;justify-content:center}
.iconbtn:hover{background:var(--hover);color:var(--text)}
.main{flex:1;min-width:0;display:flex;flex-direction:column;min-height:0;background:var(--bg)}
.topbar{height:48px;flex:0 0 48px;display:flex;align-items:center;justify-content:space-between;padding:0 16px;border-bottom:1px solid #26272b;box-shadow:0 1px 0 rgba(0,0,0,.2);background:var(--bg);z-index:5}
.topbar h1{font-size:16px;margin:0;font-weight:700;color:var(--text-bright)} .topbar .right{display:flex;gap:8px;align-items:center;color:var(--muted);font-size:13px}
.content{padding:20px 24px;overflow-y:auto;flex:1 1 auto;min-height:0}
.grid{display:grid;gap:16px} .cards{grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
.card{background:var(--bg2);border-radius:var(--radius);padding:16px} .card h2{margin:0 0 10px;font-size:12px;text-transform:uppercase;letter-spacing:.02em;color:var(--muted);font-weight:700}
.card h3{margin:0 0 8px;font-size:15px;color:var(--text-bright)} .big{font-size:28px;font-weight:700;color:var(--text-bright);margin:4px 0}
.muted{color:var(--muted)} .mono{font-family:Consolas,Monaco,"Andale Mono",ui-monospace,monospace;font-size:12px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;background:var(--accent);color:#fff;padding:8px 16px;border-radius:var(--radius-sm);border:none;font-weight:500;font-size:14px;cursor:pointer;line-height:20px;min-height:36px}
.btn:hover{background:var(--accent2);text-decoration:none} .btn.secondary{background:#4e5058;color:#fff} .btn.secondary:hover{background:#6d6f78}
.btn.danger{background:#da373c} .btn.danger:hover{background:#a12d31} .btn.small{padding:4px 10px;font-size:12px;min-height:28px;border-radius:6px} .btn.ghost{background:transparent;color:var(--muted)}
table{width:100%;border-collapse:collapse} th,td{padding:10px 12px;border-bottom:1px solid #3f4147;text-align:left;vertical-align:middle;font-size:14px} th{color:var(--muted);font-weight:700;font-size:12px;text-transform:uppercase;letter-spacing:.02em}
tr:hover td{background:#35373c40}
input,select,textarea{width:100%;background:var(--input);color:var(--text);border:none;border-radius:var(--radius-sm);padding:10px;font-size:14px} input:focus,select:focus,textarea:focus{outline:none;box-shadow:0 0 0 2px var(--accent)}
textarea{min-height:100px;resize:vertical;font-family:inherit}
.row{display:grid;grid-template-columns:1fr 1fr;gap:12px} .row3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}
label{display:block;margin-bottom:8px;font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.02em}
.pill{display:inline-flex;align-items:center;padding:2px 8px;border-radius:10px;font-size:12px;font-weight:600} .pill.ok{background:rgba(35,165,90,.18);color:#3ba55c} .pill.warn{background:rgba(240,178,50,.18);color:#f0b232} .pill.bad{background:rgba(242,63,67,.18);color:#f23f43} .pill.neutral{background:#4e5058;color:#e3e5e8}
pre{white-space:pre-wrap;word-break:break-word;background:var(--input);padding:12px;border-radius:var(--radius-sm);font-size:12px;margin:0}
.split{display:grid;grid-template-columns:300px 1fr;gap:16px;min-height:0} .list a{display:block;padding:8px 10px;border-radius:var(--radius-sm);color:var(--muted);margin-bottom:2px} .list a:hover{background:var(--hover);color:var(--text);text-decoration:none} .list a.active{background:var(--active);color:var(--text-bright)}
.scroll{max-height:70vh;overflow:auto} .scroll-x{overflow-x:auto}
.section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px;flex-wrap:wrap}
.kv{display:grid;grid-template-columns:160px 1fr;gap:8px 12px;font-size:14px} .kv .k{color:var(--muted)}
.burger{display:none;background:transparent;border:none;color:var(--text);font-size:20px;cursor:pointer;padding:4px 8px}
#toasts{position:fixed;bottom:20px;right:20px;display:flex;flex-direction:column;gap:8px;z-index:1000;max-width:min(420px,calc(100vw - 40px))}
.toast{background:#111214;color:var(--text-bright);padding:12px 14px;border-radius:var(--radius);box-shadow:0 8px 16px rgba(0,0,0,.24);border-left:4px solid var(--accent);font-size:14px;animation:toastIn .15s ease-out;transition:opacity .15s,transform .15s}
.toast.ok{border-left-color:var(--ok)} .toast.err{border-left-color:var(--bad)} .toast.warn{border-left-color:var(--warn)}
@keyframes toastIn{from{transform:translateY(10px);opacity:0}to{transform:translateY(0);opacity:1}}
.dc-select-wrap{position:relative}
.dc-dropdown{width:100%;background:#1e1f22;color:#dbdee1;border:none;border-radius:6px;padding:10px;display:flex;align-items:center;justify-content:space-between;gap:8px;cursor:pointer;font-size:14px;text-align:left;font-family:inherit}
.dc-dropdown:hover{background:#232428}
.dc-dropdown .chev{color:#b5bac1;font-size:12px;flex:0 0 auto}
.dc-dropdown .lbl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dc-dropdown-menu{position:absolute;top:calc(100% + 4px);left:0;right:0;background:#111214;border-radius:6px;box-shadow:0 8px 16px rgba(0,0,0,.4);padding:6px;max-height:260px;overflow-y:auto;z-index:80}
.dc-option{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 10px;border-radius:4px;color:#dbdee1;font-size:14px;cursor:pointer}
.dc-option:hover{background:#5865f2;color:#fff}
.dc-option.selected{background:#404249}
.dc-option .check{font-size:12px;opacity:.8}
.dc-modal-overlay{position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:2000;display:flex;align-items:center;justify-content:center;padding:16px;animation:fadeIn .1s ease-out}
.dc-modal{background:#313338;border-radius:10px;max-width:440px;width:100%;padding:24px;box-shadow:0 8px 32px rgba(0,0,0,.55);color:#dbdee1;outline:none}
.dc-modal-title{color:#f2f3f5;font-size:20px;font-weight:700;margin:0 0 8px}
.dc-modal-desc{color:#b5bac1;font-size:15px;line-height:1.45;margin:0 0 16px;white-space:pre-wrap}
.dc-modal-input{margin-bottom:16px;background:#1e1f22}
.dc-modal-actions{display:flex;justify-content:flex-end;gap:8px;background:#2b2d31;margin:20px -24px -24px;padding:16px 24px;border-radius:0 0 10px 10px}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
.mention-popup{position:absolute;left:0;right:0;bottom:100%;margin-bottom:8px;background:#2b2d31;border-radius:8px;box-shadow:0 12px 28px rgba(0,0,0,.5);max-height:280px;overflow-y:auto;z-index:40}
.mention-item{display:flex;align-items:center;gap:10px;padding:8px 10px;cursor:pointer;border-radius:6px}
.mention-item:hover,.mention-item.active{background:#404249}
.mention-item .av{width:28px;height:28px;border-radius:50%;background:#5865f2;flex:0 0 28px;object-fit:cover}
.mention-item .av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px;font-weight:700}
.mention-item .nm{color:#f2f3f5;font-size:14px}
.mention-item .meta{color:#b5bac1;font-size:12px}
.userpick-wrap{position:relative}
.userpick-results{position:absolute;left:0;right:0;top:100%;background:#111214;border:1px solid #3f4147;border-radius:var(--radius-sm);max-height:260px;overflow-y:auto;z-index:50;box-shadow:0 8px 16px rgba(0,0,0,.35);display:none}
.userpick-results.open{display:block}
.userpick-item{display:flex;align-items:center;gap:10px;padding:8px 10px;cursor:pointer} .userpick-item:hover{background:#35373c}
.userpick-item .av{width:28px;height:28px;border-radius:50%;background:#5865f2;flex:0 0 28px;object-fit:cover}
.userpick-item .av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px;font-weight:700}
.userpick-item .nm{color:#f2f3f5;font-size:14px} .userpick-item .meta{color:#b5bac1;font-size:12px}
@media(max-width:900px){
  body{overflow:auto} .app{height:auto;min-height:100vh;overflow:visible}
  .sidebar{position:fixed;left:0;top:0;bottom:0;z-index:30;transform:translateX(-105%);transition:transform .18s ease;width:280px;height:100vh}
  .sidebar.open{transform:translateX(0)}
  .burger{display:inline-block}
  .split,.row,.row3{grid-template-columns:1fr} .content{padding:14px}
  .overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:25} .overlay.open{display:block}
  .main{min-height:100vh}
}
@media(max-width:640px){.rail{display:none}}
.bottom-nav{display:none}
@media(max-width:768px){
  body{overflow:auto}
  .app{height:auto;min-height:100dvh;padding-bottom:calc(58px + env(safe-area-inset-bottom))}
  .rail{display:none}
  .main{min-height:auto}
  .topbar{height:52px;flex-basis:52px;padding:0 8px;position:sticky;top:0}
  .topbar h1{font-size:15px}
  .content{padding:12px 10px}
  input,select,textarea,.dc-dropdown{font-size:16px}
  .cards{grid-template-columns:1fr}
  .card{padding:12px;border-radius:8px}
  .btn{min-height:40px}
  .bottom-nav{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:40;background:#1e1f22;border-top:1px solid #111214;padding:6px 4px calc(6px + env(safe-area-inset-bottom));justify-content:space-around;align-items:center}
  .bottom-nav a{display:flex;flex-direction:column;align-items:center;gap:2px;color:#949ba4;font-size:11px;font-weight:600;text-decoration:none;padding:4px 10px;border-radius:8px;min-width:56px;line-height:1}
  .bottom-nav a.active{color:#fff;background:#404249}
  .bottom-nav a .icon svg{width:22px;height:22px}
  #toasts{bottom:calc(70px + env(safe-area-inset-bottom));right:10px;left:10px;max-width:none}
  .dc-modal{padding:18px;max-height:90dvh;overflow:auto;width:calc(100vw - 20px)}
  .dc-modal-actions{margin:16px -18px -18px;padding:12px 18px}
  .profile-pop{width:min(340px,calc(100vw - 12px))}
  .emoji-picker{width:calc(100vw - 12px);height:min(420px,65dvh)}
  .mention-popup{max-height:40vh}
  .split{grid-template-columns:1fr}
}
"""

PAGE_JS = """
function toggleNav(){document.getElementById('sidebar').classList.toggle('open');document.getElementById('overlay').classList.toggle('open')}
function toast(msg,type='ok'){const t=document.createElement('div');t.className='toast '+(type||'ok');t.textContent=msg;document.getElementById('toasts').appendChild(t);setTimeout(()=>{t.style.opacity='0';t.style.transform='translateY(10px)';setTimeout(()=>t.remove(),160)},3200)}
(function(){
  const params=new URLSearchParams(location.search);
  const notice=params.get('notice'); const err=params.get('error');
  if(notice) toast(notice,'ok'); if(err) toast(err,'err');
  if(notice||err){params.delete('notice');params.delete('error'); const q=params.toString(); history.replaceState(null,'',location.pathname+(q?'?'+q:''))}
  try{const st=sessionStorage.getItem('toast'); if(st){const d=JSON.parse(st); toast(d.msg,d.type||'ok'); sessionStorage.removeItem('toast')}}catch(e){}
  try{const sy=sessionStorage.getItem('scrollY'); if(sy!==null){const c=document.querySelector('.content'); if(c) c.scrollTop=parseInt(sy,10); sessionStorage.removeItem('scrollY')}}catch(e){}
})();
document.addEventListener('submit', async (ev)=>{
  const form=ev.target; if(!(form instanceof HTMLFormElement)) return;
  if(form.dataset.noajax==='1') return;
  if(form.method.toLowerCase()!=='post') return;
  ev.preventDefault();
  const btn=form.querySelector('button[type=submit],button:not([type])');
  if(btn) btn.disabled=true;
  try{
    const fd=new FormData(form);
    const res=await fetch(form.action||location.href,{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const ct=res.headers.get('content-type')||'';
    if(ct.includes('application/json')){
      const data=await res.json();
      if(data.ok){
        const msg=data.notice||'Done';
        if(data.redirect){ sessionStorage.setItem('toast',JSON.stringify({msg,type:'ok'})); location.href=data.redirect; return; }
        sessionStorage.setItem('toast',JSON.stringify({msg,type:'ok'}));
        const c=document.querySelector('.content'); if(c) sessionStorage.setItem('scrollY', String(c.scrollTop));
        location.reload();
      } else { toast(data.error||'Action failed','err'); }
    } else {
      if(res.redirected){ location.href=res.url; return; }
      const c=document.querySelector('.content'); if(c) sessionStorage.setItem('scrollY', String(c.scrollTop));
      location.reload();
    }
  }catch(e){ toast('Request failed: '+e.message,'err'); }
  finally{ if(btn) btn.disabled=false; }
});

function esc(s){return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
function initUserPickers(root=document){
  root.querySelectorAll('input[data-user-pick="1"]').forEach(inp=>{
    if(inp.dataset.upReady) return; inp.dataset.upReady='1';
    const wrap=document.createElement('div'); wrap.className='userpick-wrap';
    inp.parentNode.insertBefore(wrap, inp); wrap.appendChild(inp);
    const resBox=document.createElement('div'); resBox.className='userpick-results'; wrap.appendChild(resBox);
    let timer=null;
    inp.setAttribute('autocomplete','off');
    inp.setAttribute('placeholder', inp.getAttribute('placeholder') || 'Search name, nickname, username, or paste ID...');
    async function search(q){
      if(!q || q.length < 1){ resBox.classList.remove('open'); resBox.innerHTML=''; return; }
      try{
        const r=await fetch('/api/members/search?q='+encodeURIComponent(q), {headers:{'Accept':'application/json'}});
        const data=await r.json();
        const list=(data.members||[]);
        if(!list.length){ resBox.innerHTML='<div class="userpick-item"><span class="meta">No members found</span></div>'; resBox.classList.add('open'); return; }
        resBox.innerHTML=list.map(m=>{
          const av=m.avatar_url?`<img class="av" src="${esc(m.avatar_url)}" alt="">`:`<div class="av ph">${esc(((m.name||m.username||'?')[0]||'?').toUpperCase())}</div>`;
          const meta=esc([m.username?('@'+m.username):null, m.real_name, m.id].filter(Boolean).join(' · '));
          return `<div class="userpick-item" data-id="${esc(m.id)}" data-label="${esc(m.name||m.username||m.id)}">${av}<div style="min-width:0"><div class="nm">${esc(m.name||m.username||m.id)}</div><div class="meta" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${meta}</div></div></div>`;
        }).join('');
        resBox.classList.add('open');
        resBox.querySelectorAll('.userpick-item[data-id]').forEach(it=>{
          it.addEventListener('mousedown',(e)=>{ e.preventDefault(); if(inp.dataset.userPickMulti==='1'){ const ids=inp.value.split(',').map(s=>s.trim()).filter(Boolean); if(!ids.includes(it.dataset.id)) ids.push(it.dataset.id); inp.value=ids.join(', '); } else { inp.value=it.dataset.id; } resBox.classList.remove('open'); inp.dataset.pickedLabel=it.dataset.label||''; inp.dispatchEvent(new Event('change',{bubbles:true})); showPickLabel(inp, it.dataset.label, it.dataset.id); inp.focus(); });
        });
      }catch(e){ }
    }
    function showPickLabel(inp,label,id){
      let hint = wrap.querySelector('.userpick-hint');
      if(!hint){ hint=document.createElement('div'); hint.className='userpick-hint muted'; hint.style.cssText='font-size:12px;margin-top:4px'; wrap.appendChild(hint); }
      hint.textContent = label ? ('Selected: '+label+' ('+id+')') : '';
    }
    inp.addEventListener('input', ()=>{ clearTimeout(timer); const raw=(inp.dataset.userPickMulti==='1'?inp.value.split(',').pop():inp.value); const v=raw.trim(); if(/^\\d{5,}$/.test(v)){ resBox.classList.remove('open'); showPickLabel(inp,'',v); return; } timer=setTimeout(()=>search(v), 220); });
    inp.addEventListener('focus', ()=>{ const raw=(inp.dataset.userPickMulti==='1'?inp.value.split(',').pop():inp.value); const v=raw.trim(); if(v && !/^\\d{17,}$/.test(v)) search(v); });
    inp.addEventListener('blur', ()=>{ setTimeout(()=>resBox.classList.remove('open'), 150); });
  });
}
document.addEventListener('DOMContentLoaded', ()=>initUserPickers());

document.addEventListener('submit', async (ev)=>{
  const form=ev.target;
  if(!(form instanceof HTMLFormElement) || form.dataset.console!=='1') return;
  ev.preventDefault();
  const out=document.getElementById(form.dataset.consoleTarget||'consoleOut');
  const btn=form.querySelector('button[type=submit]');
  if(btn) btn.disabled=true;
  if(out) out.textContent='Running…';
  try{
    const fd=new FormData(form);
    const res=await fetch(form.action,{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const data=await res.json();
    if(out) out.textContent = data.ok ? (data.output||data.notice||'Done') : ('Error: '+(data.error||'failed'));
    if(data.ok && data.notice) toast(data.notice,'ok');
  }catch(e){ if(out) out.textContent='Request failed: '+e.message; }
  finally{ if(btn) btn.disabled=false; }
});

function dcModal(opts={}){
  return new Promise((resolve)=>{
    const overlay=document.createElement('div'); overlay.className='dc-modal-overlay';
    const inputHtml = opts.input ? (opts.input.multiline
      ? `<textarea class="dc-modal-input" rows="3">${esc(opts.input.value||'')}</textarea>`
      : `<input class="dc-modal-input" value="${esc(opts.input.value||'')}" placeholder="${esc(opts.input.placeholder||'')}">`) : '';
    overlay.innerHTML=`<div class="dc-modal" role="dialog" aria-modal="true"><h3 class="dc-modal-title">${esc(opts.title||'')}</h3>${opts.description?`<p class="dc-modal-desc">${esc(opts.description)}</p>`:''}${inputHtml}<div class="dc-modal-actions">${opts.cancelText!==null?`<button type="button" class="btn secondary" data-act="cancel">${esc(opts.cancelText||'Cancel')}</button>`:''}<button type="button" class="btn ${opts.danger?'danger':''}" data-act="ok">${esc(opts.confirmText||'OK')}</button></div></div>`;
    document.body.appendChild(overlay);
    const modal=overlay.querySelector('.dc-modal');
    const input=overlay.querySelector('.dc-modal-input');
    let done=false;
    const close=(val)=>{ if(done) return; done=true; overlay.remove(); resolve(val); };
    overlay.querySelector('[data-act=ok]').addEventListener('click', ()=>close(input?input.value:true));
    const cancel=overlay.querySelector('[data-act=cancel]'); if(cancel) cancel.addEventListener('click', ()=>close(null));
    overlay.addEventListener('mousedown',(ev)=>{ if(ev.target===overlay) close(null); });
    overlay.addEventListener('keydown',(ev)=>{
      if(ev.key==='Escape'){ ev.preventDefault(); ev.stopPropagation(); close(null); }
      else if(ev.key==='Enter' && (!input || input.tagName!=='TEXTAREA')){ ev.preventDefault(); close(input?input.value:true); }
      else if(ev.key==='Enter' && (ev.ctrlKey||ev.metaKey)){ ev.preventDefault(); close(input?input.value:true); }
    });
    if(input){ input.focus(); if(opts.input && opts.input.multiline){ try{ input.setSelectionRange(input.value.length,input.value.length); }catch(e){} } }
    else modal.focus();
  });
}
// Turn native inline confirm() handlers into Discord-styled modals.
document.addEventListener('submit', (ev)=>{
  const form=ev.target;
  if(!(form instanceof HTMLFormElement)) return;
  const inline=form.getAttribute('onsubmit')||'';
  const mt=inline.match(/return\\s+confirm\\('([\\s\\S]*)'\\)\\s*;?\\s*$/);
  if(!mt || form.dataset.dcConfirmed==='1') return;
  ev.preventDefault(); ev.stopImmediatePropagation();
  dcModal({title:'Are you sure?', description:mt[1], confirmText:'Confirm', danger:true}).then(ok=>{
    if(!ok) return;
    const attr=form.getAttribute('onsubmit');
    form.removeAttribute('onsubmit');
    form.dataset.dcConfirmed='1';
    form.requestSubmit();
    setTimeout(()=>{ if(attr) form.setAttribute('onsubmit',attr); delete form.dataset.dcConfirmed; }, 0);
  });
}, true);

function attachMentionBox(el){
  if(el.dataset.mentionReady) return; el.dataset.mentionReady='1';
  const wrap=document.createElement('div'); wrap.style.position='relative';
  el.parentNode.insertBefore(wrap, el); wrap.appendChild(el);
  const pop=document.createElement('div'); pop.className='mention-popup'; pop.hidden=true; wrap.appendChild(pop);
  let state={open:false, items:[], idx:0, start:0, query:''};
  function render(){
    if(!state.open){ pop.hidden=true; pop.innerHTML=''; return; }
    pop.hidden=false;
    if(!state.items.length){ pop.innerHTML='<div class="mention-item"><span class="meta">No matches</span></div>'; return; }
    pop.innerHTML=state.items.map((m,i)=>`<div class="mention-item${i===state.idx?' active':''}" data-idx="${i}"><div class="av ph">${esc(((m.name||'?')[0]||'?').toUpperCase())}</div><div style="min-width:0"><div class="nm">${esc(m.name)}</div><div class="meta">@${esc(m.username||'')}</div></div></div>`).join('');
    pop.querySelectorAll('.mention-item[data-idx]').forEach(x=>x.addEventListener('mousedown',(e)=>{e.preventDefault(); pick(parseInt(x.dataset.idx,10));}));
  }
  function pick(i){
    const m=state.items[i]; if(!m) return;
    const pos=el.selectionStart||0;
    const before=el.value.slice(0,state.start), after=el.value.slice(pos);
    const ins='<@'+m.id+'> ';
    el.value=before+ins+after; const np=(before+ins).length; el.selectionStart=el.selectionEnd=np;
    state.open=false; render(); el.focus();
  }
  let timer=null;
  el.addEventListener('input', ()=>{
    const pos=el.selectionStart||0; const upto=el.value.slice(0,pos);
    const mt=upto.match(/(^|\\s)@([^\\s@]{0,32})$/);
    if(!mt){ state.open=false; render(); return; }
    const q=mt[2]; state.start=pos-q.length-1; state.query=q;
    clearTimeout(timer);
    timer=setTimeout(async ()=>{
      try{ const r=await fetch('/api/members/search?q='+encodeURIComponent(q),{headers:{'Accept':'application/json'}}); const d=await r.json(); if(state.query!==q) return; state.items=(d.members||[]).slice(0,10); state.idx=0; state.open=true; render(); }catch(e){}
    }, 180);
  });
  el.addEventListener('keydown',(ev)=>{
    if(!state.open) return;
    if(ev.key==='ArrowDown'){ev.preventDefault(); state.idx=(state.idx+1)%Math.max(1,state.items.length); render();}
    else if(ev.key==='ArrowUp'){ev.preventDefault(); state.idx=(state.idx-1+state.items.length)%Math.max(1,state.items.length); render();}
    else if(ev.key==='Enter'||ev.key==='Tab'){ev.preventDefault(); pick(state.idx);}
    else if(ev.key==='Escape'){state.open=false; render();}
  });
  el.addEventListener('blur', ()=>setTimeout(()=>{state.open=false; render();},150));
}
document.querySelectorAll('textarea[data-mention="1"]').forEach(attachMentionBox);

function enhanceSelects(root){
  (root||document).querySelectorAll('select:not([data-custom-ready])').forEach(sel=>{
    sel.dataset.customReady='1';
    const wrap=document.createElement('div'); wrap.className='dc-select-wrap';
    sel.parentNode.insertBefore(wrap, sel); wrap.appendChild(sel);
    sel.style.display='none';
    const btn=document.createElement('button'); btn.type='button'; btn.className='dc-dropdown';
    const menu=document.createElement('div'); menu.className='dc-dropdown-menu'; menu.hidden=true;
    wrap.appendChild(btn); wrap.appendChild(menu);
    const label=()=>{ const o=sel.options[sel.selectedIndex]; btn.innerHTML=`<span class="lbl">${esc(o?o.text:'')}</span><span class="chev">▾</span>`; };
    const build=()=>{ menu.innerHTML=[...sel.options].map((o,i)=>`<div class="dc-option${o.selected?' selected':''}" data-i="${i}"><span>${esc(o.text)}</span><span class="check">${o.selected?'✓':''}</span></div>`).join('') || '<div class="dc-option">No options</div>'; };
    btn.addEventListener('click',(ev)=>{ ev.stopPropagation(); document.querySelectorAll('.dc-dropdown-menu').forEach(m=>{ if(m!==menu) m.hidden=true; }); menu.hidden=!menu.hidden; if(!menu.hidden) build(); });
    menu.addEventListener('click',(ev)=>{ const opt=ev.target.closest('.dc-option[data-i]'); if(!opt) return; sel.selectedIndex=parseInt(opt.dataset.i,10); sel.dispatchEvent(new Event('change',{bubbles:true})); sel.dispatchEvent(new Event('input',{bubbles:true})); label(); menu.hidden=true; });
    sel.addEventListener('change', label);
    document.addEventListener('click', ()=>{ menu.hidden=true; });
    label();
  });
}
enhanceSelects(document);
document.querySelectorAll('table').forEach(tbl=>{
  const parent=tbl.parentElement;
  if(parent && !parent.classList.contains('scroll-x')){ const w=document.createElement('div'); w.className='scroll-x'; parent.insertBefore(w, tbl); w.appendChild(tbl); }
});
initUserPickers();
"""

PAGE_TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='16' fill='%235865f2'/><text x='32' y='43' font-size='28' font-family='sans-serif' font-weight='700' fill='white' text-anchor='middle'>CR</text></svg>">
<title>__TITLE__ - CR²</title>
<style>__CSS__</style></head><body>
<div class="app">
  <nav class="rail">__RAIL__</nav>
  <aside class="sidebar" id="sidebar">
    <div class="sb-head"><div class="brand">__BRAND__</div></div>
    <nav class="nav">__NAV__</nav>
    <div class="sb-foot">__USER__</div>
  </aside>
  <div class="overlay" id="overlay" onclick="toggleNav()"></div>
  <main class="main">
    <div class="topbar"><div style="display:flex;align-items:center;gap:10px;min-width:0"><button class="burger" onclick="toggleNav()">☰</button><h1 style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">__TITLE__</h1></div><div class="right"></div></div>
    <div class="content" id="content">__BODY__</div>
  </main>
</div>
<nav class="bottom-nav">__BOTTOMNAV__</nav>
<div id="toasts"></div>
<script>__JS__</script>
</body></html>"""

BARE_TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='16' fill='%235865f2'/><text x='32' y='43' font-size='28' font-family='sans-serif' font-weight='700' fill='white' text-anchor='middle'>CR</text></svg>">
<title>__TITLE__ - CR²</title>
<style>__CSS__</style></head><body>
__BODY__
<div id="toasts"></div>
<script>__JS__</script>
</body></html>"""


def _nav_html(active: str) -> str:
    out = []
    for href, label, key, icon_key in NAV_ITEMS:
        cls = ' class="active"' if key == active else ""
        out.append(f'<a href="{href}"{cls}><span class="ni">{ICONS.get(icon_key, "")}</span><span class="nl">{e(label)}</span></a>')
    return "".join(out)


def _user_html(user: dict | None) -> str:
    if not user:
        return '<a href="/login" class="btn small">Login</a>'
    uname = e(user.get("global_name") or user.get("username") or user.get("id"))
    avatar = user.get("avatar")
    uid = user.get("id")
    avatar_url = f"https://cdn.discordapp.com/avatars/{e(uid)}/{e(avatar)}.png?size=64" if avatar and uid else ""
    av = f'<img class="uav" src="{avatar_url}" alt="">' if avatar_url else '<div class="uav ph">?</div>'
    return f'<div class="userbox">{av}<div class="uinfo"><div class="uname">{uname}</div><div class="usub">Online</div></div><a href="/logout" class="iconbtn" title="Logout">{ICONS["logout"]}</a></div>'


def _rail_avatar(user: dict | None) -> str:
    if not user:
        return '<a class="rail-user" href="/login" title="Login">?</a>'
    uname = e(user.get("global_name") or user.get("username") or user.get("id"))
    avatar = user.get("avatar")
    uid = user.get("id")
    if avatar and uid:
        inner = f'<img src="https://cdn.discordapp.com/avatars/{e(uid)}/{e(avatar)}.png?size=64" alt="">'
    else:
        inner = e((user.get("username") or user.get("id") or "?")[:1].upper())
    return f'<a class="rail-user" href="/" title="{uname}">{inner}</a>'


def rail_html(active: str, guild: dict | None, user: dict | None) -> str:
    guild = guild or {}
    if guild.get("icon_url"):
        icon_html = f'<img src="{e(guild["icon_url"])}" alt="">'
    else:
        icon_html = e((guild.get("name") or "CR")[:2].upper())
    parts = [f'<a class="srv-ic" href="/" title="{e(guild.get("name") or "Dashboard")}">{icon_html}</a>', '<div class="rail-sep"></div>']
    for href, label, key, icon_key in NAV_ITEMS:
        cls = "nav-ic active" if key == active else "nav-ic"
        parts.append(f'<a class="{cls}" href="{href}" title="{e(label)}">{ICONS.get(icon_key, "")}</a>')
    parts.append('<div class="rail-spacer"></div>')
    parts.append(_rail_avatar(user))
    parts.append(f'<a class="nav-ic rail-logout" href="/logout" title="Logout">{ICONS["logout"]}</a>')
    return "".join(parts)


def _bottom_nav_html(active: str) -> str:
    items = [
        ("/", "Home", "overview", "home"),
        ("/members", "Members", "members", "users"),
        ("/server-view", "Server", "serverview", "chat"),
        ("/messages", "Messages", "messages", "mail"),
        ("/bot", "Bot", "bot", "bot"),
    ]
    out = []
    for href, label, key, icon_key in items:
        cls = ' class="active"' if key == active else ""
        out.append(f'<a href="{href}"{cls}><span class="icon">{ICONS.get(icon_key, "")}</span><span>{e(label)}</span></a>')
    return "".join(out)


def page(title: str, body: str, user: dict | None = None, active: str = "", bare: bool = False, guild: dict | None = None, brand: str = "CR²") -> str:
    tpl = BARE_TEMPLATE if bare else PAGE_TEMPLATE
    return (tpl
            .replace("__TITLE__", e(title))
            .replace("__CSS__", PAGE_CSS)
            .replace("__RAIL__", rail_html(active, guild, user))
            .replace("__BRAND__", e(brand))
            .replace("__NAV__", _nav_html(active))
            .replace("__USER__", _user_html(user))
            .replace("__BODY__", body)
            .replace("__BOTTOMNAV__", _bottom_nav_html(active))
            .replace("__JS__", PAGE_JS))


def html_response(title: str, body: str, request: web.Request, active: str = "", status: int = 200, bare: bool = False) -> web.Response:
    user = request.get("user")
    if user is None:
        sess_user = None
        try:
            from dashboard.session import get_session
            sess_user = (get_session(request) or {}).get("user")
        except Exception:
            sess_user = None
        user = sess_user
    guild = None
    if not bare:
        try:
            bot = request.app.get("bot")
            if bot:
                from dashboard.discord_api import get_guild
                g = get_guild(bot)
                if g:
                    guild = {"name": g.name, "icon_url": str(g.icon.url) if g.icon else ""}
        except Exception:
            guild = None
    return web.Response(text=page(title, body, user=user, active=active, bare=bare, guild=guild), content_type="text/html", status=status)


def json_response(data: Any, status: int = 200) -> web.Response:
    return web.json_response(data, status=status, dumps=lambda x: json.dumps(x, ensure_ascii=False, default=str))
