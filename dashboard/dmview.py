"""Direct Messages view for the bot's DMs, reusing the chat client."""

from __future__ import annotations

import discord
from aiohttp import web

import config
from dashboard.auth import require_staff_http
from dashboard.discord_api import fetch_channel_messages, fetch_members_snapshot, get_guild
from dashboard.realtime import MESSAGE_CACHE
from dashboard.serverview import _js_json, build_member_map, render_chat_js
from dashboard.sv_css import SV_CSS
from dashboard.ui import ICONS, e, html_response

_TEXT_TYPES = {"text", "news", "public_thread", "private_thread", "news_thread", "voice", "stage_voice"}

_POPUPS = """
<div id="profilePop" class="profile-pop" hidden></div>
<div id="rolePop" class="role-pop" hidden></div>
<div id="mediaViewer" class="media-viewer" hidden>
  <div class="mv-bar"><span class="mv-name" id="mediaViewerName"></span><div class="mv-tools"><button type="button" class="mv-btn mv-zoom-out" title="Zoom out">−</button><button type="button" class="mv-btn mv-zoom-in" title="Zoom in">+</button><a class="mv-btn" id="mediaViewerDl" href="#" target="_blank" rel="noopener" title="Open original">⤓</a><button type="button" class="mv-btn mv-close" title="Close">✕</button></div></div>
  <div class="mv-stage"><img id="mediaViewerImg" alt=""></div>
</div>
<div id="ctxMenu" class="ctx-menu" hidden></div>
<div id="emojiPicker" class="emoji-picker" hidden>
  <div class="emoji-search"><input id="emojiSearch" placeholder="Search emoji"></div>
  <div class="emoji-tabs" id="emojiTabs"></div>
  <div class="emoji-grid" id="emojiGrid"></div>
</div>
"""

_DM_HTML = """<div class="sv dm-sv" style="height:calc(100vh - 48px);margin:-20px -24px">
  <div class="channels">
    <div class="ch-head"><span class="ch-title">Direct Messages</span></div>
    <div class="ch-list">
      <form method="post" action="/dm-start" style="padding:8px;display:flex;gap:6px;align-items:center">
        <input name="user_id" data-user-pick="1" placeholder="Find someone..." style="min-width:0">
        <button class="btn small" type="submit" title="Start DM">+</button>
      </form>
      __DM_ITEMS__
    </div>
  </div>
  <main class="chat">
    <header class="chat-head">
      <button class="iconbtn back-btn" id="backBtn" title="Back to conversations">←</button>
      <span class="hash">@</span><span class="chat-name" id="chanName">__DM_NAME__</span>
      <span class="chat-topic" id="chanTopic" style="__TOPIC_STYLE__">__DM_SUB__</span>
      <div class="chat-tools"><button class="iconbtn" id="refreshBtn" title="Refresh">__ICON_REFRESH__</button></div>
    </header>
    <div class="msgs" id="msgPane"><div id="msgList"></div></div>
    <div class="composer-wrap">
      <div class="reply-bar" id="replyBar" hidden></div>
      <div id="fileChip"></div>
      <form id="composer" data-noajax="1">
        <div class="composer">
          <button type="button" class="plus" id="plusBtn" title="Upload a file">__ICON_PLUS__</button>
          <input type="file" id="fileInput" hidden>
          <div class="composer-input-wrap">
            <textarea id="composerInput" class="composer-input" rows="1" placeholder="Message @__DM_NAME__" __DISABLED__></textarea>
            <button type="button" class="emoji-btn" id="emojiBtn" title="Emoji">__ICON_SMILE__</button>
          </div>
          <button class="send-btn" id="sendBtn" type="submit" title="Send" __DISABLED__>__ICON_SEND__</button>
        </div>
      </form>
      <div class="composer-hint">Enter to send · Shift+Enter for a new line</div>
      <div id="mentionPopup" class="mention-popup" hidden></div>
    </div>
  </main>
</div>
__POPUPS__
"""

_DM_CSS = """
.dm-av{width:32px;height:32px;border-radius:50%;background:#5865f2;flex:0 0 32px;object-fit:cover}
.dm-av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:12px}
.dm-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dm-item{display:flex;align-items:center;gap:10px}
"""


def _dm_channels(bot) -> list[dict]:
    out = []
    for ch in getattr(bot, "private_channels", []):
        if isinstance(ch, discord.DMChannel):
            r = ch.recipient
            out.append({
                "id": str(ch.id),
                "name": (r.display_name if r else "Direct Message"),
                "sub": ("@" + r.name) if r and r.name else "",
                "avatar_url": str(r.display_avatar.url) if r and r.display_avatar else "",
                "user": r,
            })
        elif isinstance(ch, discord.GroupChannel):
            names = [r.display_name for r in ch.recipients]
            out.append({
                "id": str(ch.id),
                "name": ch.name or (", ".join(names) if names else "Group DM"),
                "sub": "Group DM",
                "avatar_url": "",
                "user": None,
            })
    out.sort(key=lambda d: (d["name"] or "").lower())
    return out


def _dm_items(dms: list[dict], active_id: str) -> str:
    items = []
    for d in dms:
        av = f'<img class="dm-av" src="{e(d["avatar_url"])}" alt="">' if d.get("avatar_url") else f'<div class="dm-av ph">{e(((d.get("name") or "?")[:1]).upper())}</div>'
        active = " active" if str(d["id"]) == str(active_id) else ""
        items.append(
            f'<a class="ch-item dm-item{active}" href="/dm-view?channel={e(d["id"])}" data-channel-id="{e(d["id"])}" '
            f'data-name="{e(d.get("name"))}" data-topic="{e(d.get("sub"))}">{av}'
            f'<span class="dm-name">{e(d.get("name"))}</span></a>'
        )
    return "".join(items) or '<div class="muted" style="padding:8px">No DMs yet.</div>'


async def dm_view(request: web.Request) -> web.Response:
    user = await require_staff_http(request)
    bot = request.app["bot"]
    cache = request.app["cache"]
    dms = _dm_channels(bot)
    selected_id = request.query.get("channel") or (dms[0]["id"] if dms else "")
    selected = next((d for d in dms if str(d["id"]) == str(selected_id)), None)
    if selected is None and dms:
        selected = dms[0]
        selected_id = selected["id"]

    messages: list[dict] = []
    next_before = ""
    if selected_id:
        try:
            data = await fetch_channel_messages(bot, int(selected_id), limit=getattr(config, "DASHBOARD_MESSAGE_PAGE_SIZE", 50))
            MESSAGE_CACHE.reconcile(selected_id, list(reversed(data.get("messages") or [])))
            messages = MESSAGE_CACHE.list(selected_id)
            next_before = str(messages[0]["id"]) if messages else ""
        except Exception:  # noqa: BLE001
            messages, next_before = [], ""

    guild = get_guild(bot)
    try:
        members = await cache.get_or_set("members", lambda: fetch_members_snapshot(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    except Exception:  # noqa: BLE001
        members = []
    member_map = build_member_map(bot, members)
    for d in dms:
        u = d.get("user")
        if u is not None and str(u.id) not in member_map:
            member_map[str(u.id)] = {
                "id": str(u.id), "name": u.display_name, "username": u.name,
                "global_name": getattr(u, "global_name", None), "real_name": "",
                "avatar_url": str(u.display_avatar.url) if u.display_avatar else "",
                "status": "", "presence": "offline", "roles": [],
                "joined_at": None, "created_at": None, "bot": False,
            }

    name = selected["name"] if selected else "Direct Messages"
    sub = selected.get("sub") if selected else ""
    js = render_chat_js(
        channel_id=selected_id,
        guild_id=str(guild.id) if guild else "",
        bot_id=str(bot.user.id) if bot.user else "",
        bot_name=str(bot.user) if bot.user else "Bot",
        member_map=member_map,
        roles_json=[],
        channels_json=[],
        messages=messages,
        next_before=next_before,
        base_path="/dm-view",
        chat_prefix="@",
    )
    html = _DM_HTML
    for key, value in {
        "__DM_ITEMS__": _dm_items(dms, selected_id),
        "__DM_NAME__": e(name),
        "__DM_SUB__": e(sub),
        "__TOPIC_STYLE__": "" if sub else "display:none",
        "__DISABLED__": "" if selected else "disabled",
        "__ICON_REFRESH__": ICONS["refresh"],
        "__ICON_PLUS__": ICONS["plus"],
        "__ICON_SMILE__": ICONS["smile"],
        "__ICON_SEND__": ICONS["send"],
        "__POPUPS__": _POPUPS,
    }.items():
        html = html.replace(key, value)
    html += f"<style>{SV_CSS}{_DM_CSS}</style><script>{js}</script>"
    return html_response("Direct Messages", html, request, active="dms")


async def dm_start(request: web.Request) -> web.Response:
    await require_staff_http(request)
    bot = request.app["bot"]
    data = await request.post()
    raw = str(data.get("user_id") or "").strip()
    if not raw.isdigit():
        raise web.HTTPFound(location="/dm-view")
    uid = int(raw)
    try:
        target = bot.get_user(uid) or await bot.fetch_user(uid)
        dm = target.dm_channel or await target.create_dm()
        raise web.HTTPFound(location=f"/dm-view?channel={dm.id}")
    except web.HTTPException:
        raise
    except Exception:
        raise web.HTTPFound(location="/dm-view")
