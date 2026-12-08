"""Discord-like Server View: browse channels, read and act as the bot."""

from __future__ import annotations

import json
from typing import Any

import discord
from aiohttp import web

import config
from dashboard.discord_api import (
    fetch_channel_messages,
    fetch_members_snapshot,
    fetch_server_structure,
    get_guild,
)
from dashboard.realtime import MESSAGE_CACHE
from dashboard.sv_css import SV_CSS
from dashboard.sv_js import SV_JS
from dashboard.ui import ICONS, NAV_ITEMS, e, html_response, rail_html

_TEXT_TYPES = {"text", "news", "public_thread", "private_thread", "news_thread", "voice", "stage_voice"}


def _js_json(value: Any) -> str:
    """JSON safe to inline inside a <script> block."""
    return json.dumps(value, ensure_ascii=False, default=str).replace("</", "<\\/")


def _ordered_channels(struct: dict) -> list[tuple[dict | None, dict]]:
    out: list[tuple[dict | None, dict]] = []
    for cat in struct.get("categories") or []:
        for ch in cat.get("channels") or []:
            out.append((cat, ch))
    for ch in struct.get("uncategorized") or []:
        out.append((None, ch))
    return out


def _presence_color(status: str | None) -> str:
    return {"online": "#23a55a", "idle": "#f0b232", "dnd": "#f23f43"}.get(status or "", "#80848e")


def _channels_html(ordered: list[tuple[dict | None, dict]], active_id: str) -> str:
    out: list[str] = []
    current_cat = object()
    for cat, ch in ordered:
        cat_name = cat.get("name") if cat else "Channels"
        if cat_name != current_cat:
            current_cat = cat_name
            out.append(f'<div class="ch-cat"><span>{e(cat_name)}</span></div>')
        is_voice = "voice" in (ch.get("type") or "") or "stage" in (ch.get("type") or "")
        active = " active" if str(ch.get("id")) == str(active_id) else ""
        if is_voice:
            out.append(f'<a class="ch-item voice{active}" href="/server-view?channel={e(ch.get("id"))}" data-channel-id="{e(ch.get("id"))}" data-name="{e(ch.get("name"))}" data-topic="{e(ch.get("topic") or "")}" title="{e(ch.get("name"))}"><span class="ch-hash">🔊</span><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{e(ch.get("name"))}</span></a>')
            vm_rows = []
            for vm in (ch.get("voice_members") or []):
                vav = f'<img class="v-av" src="{e(vm.get("avatar_url"))}" alt="">' if vm.get("avatar_url") else f'<div class="v-av ph">{e(((vm.get("display_name") or vm.get("name") or "?")[:1]).upper())}</div>'
                flags = ""
                if vm.get("self_mute") or vm.get("mute"): flags += f'<span class="vm-ic" title="Muted">{ICONS["mic-off"]}</span>'
                if vm.get("self_deaf") or vm.get("deaf"): flags += f'<span class="vm-ic" title="Deafened">{ICONS["headset-off"]}</span>'
                if vm.get("camera"): flags += f'<span class="vm-ic" title="Camera on">{ICONS["video"]}</span>'
                live = '<span class="live-pill">LIVE</span>' if vm.get("streaming") else ""
                vm_rows.append(f'<div class="voice-member" data-profile="{e(vm.get("id"))}" title="{e(vm.get("name"))}">{vav}<span class="vm-name">{e(vm.get("display_name") or vm.get("name"))}</span>{live}<span class="vm-flags">{flags}</span></div>')
            out.append(f'<div class="voice-members" data-vm-channel="{e(ch.get("id"))}">{"".join(vm_rows)}</div>')
        else:
            out.append(
                f'<a class="ch-item{active}" href="/server-view?channel={e(ch.get("id"))}" data-channel-id="{e(ch.get("id"))}" '
                f'data-name="{e(ch.get("name"))}" data-topic="{e(ch.get("topic") or "")}">'
                f'<span class="ch-hash">#</span><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{e(ch.get("name"))}</span></a>'
            )
    return "".join(out)


def _members_html(bot, struct: dict, members: list[dict]) -> str:
    role_by_name = {r.get("name"): r for r in (struct.get("roles") or [])}
    groups: dict[str, list[dict]] = {}
    for m in members:
        key = m.get("top_role") or "Members"
        groups.setdefault(key, []).append(m)

    def pos(name: str) -> int:
        return int((role_by_name.get(name) or {}).get("position") or -1)

    out: list[str] = []
    for name in sorted(groups, key=pos, reverse=True):
        arr = groups[name]
        color = (role_by_name.get(name) or {}).get("color") or "#f2f3f5"
        if color in ("#000000", "#010101"):
            color = "#f2f3f5"
        out.append(f'<div class="mem-group">{e(name)} — {len(arr)}</div>')
        for m in arr[:100]:
            av = f'<img class="av" src="{e(m.get("avatar_url"))}" alt="">' if m.get("avatar_url") else f'<div class="av ph">{e(((m.get("display_name") or m.get("name") or "?")[:1]).upper())}</div>'
            dot = f'<span class="presence-dot" style="background:{_presence_color(m.get("presence"))}"></span>'
            out.append(f'<div class="member" data-profile="{e(m.get("id"))}" data-member-id="{e(m.get("id"))}" title="{e(m.get("name"))}"><div class="avwrap">{av}{dot}</div><div style="min-width:0"><div class="name" style="color:{e(color)}">{e(m.get("display_name") or m.get("name"))}</div></div></div>')
        if len(arr) > 100:
            out.append(f'<div class="member muted">+{len(arr)-100} more</div>')
    if bot.user:
        out.append('<div class="mem-group">Bots — 1</div>')
        av = f'<img class="av" src="{e(str(bot.user.display_avatar.url))}" alt="">' if bot.user.display_avatar else '<div class="av ph">B</div>'
        out.append(f'<div class="member">{av}<div style="min-width:0"><div class="name" style="color:#f2f3f5">{e(str(bot.user))}</div></div></div>')
    return "".join(out) or '<div class="muted" style="padding:8px">No members</div>'


def render_chat_js(*, channel_id: str, guild_id: str, bot_id: str, bot_name: str,
                   member_map: dict, roles_json: list, channels_json: list,
                   messages: list, next_before: str, base_path: str,
                   chat_prefix: str = "#") -> str:
    """Fill the shared chat client (SV_JS) for a page."""
    js = SV_JS
    js = js.replace("__CHANNEL_ID__", _js_json(channel_id))
    js = js.replace("__GUILD_ID__", _js_json(guild_id))
    js = js.replace("__BOT_ID__", _js_json(bot_id))
    js = js.replace("__BOT_NAME__", _js_json(bot_name))
    js = js.replace("__MEMBERS_JSON__", _js_json(member_map))
    js = js.replace("__ROLES_JSON__", _js_json(roles_json))
    js = js.replace("__CHANNELS__", _js_json(channels_json))
    js = js.replace("__MESSAGES__", _js_json(messages))
    js = js.replace("__NEXT__", _js_json(next_before))
    js = js.replace("__BASE_PATH__", _js_json(base_path))
    js = js.replace("__CHAT_PREFIX__", _js_json(chat_prefix))
    js = js.replace("__ICON_JSON__", _js_json(ICONS))
    return js


_SV_HTML = """<div class="sv" id="svRoot">
  <nav class="rail">__RAIL__</nav>
  <div class="channels">
    <div class="ch-head"><span class="ch-title">__GUILD_NAME__</span><a class="iconbtn mobile-home" href="/" title="Dashboard">__ICON_HOME__</a></div>
    <div class="ch-list">__CHANNELS__</div>
  </div>
  <main class="chat">
    <header class="chat-head">
      <button class="iconbtn back-btn" id="backBtn" title="Back to channels">←</button>
      <span class="hash">#</span><span class="chat-name" id="chanName">__CHANNEL_NAME__</span>
      <span class="chat-topic" id="chanTopic" style="__TOPIC_STYLE__">__CHANNEL_TOPIC__</span>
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
            <textarea id="composerInput" class="composer-input" rows="1" placeholder="Message #__CHANNEL_NAME__" __DISABLED__></textarea>
            <button type="button" class="emoji-btn" id="emojiBtn" title="Emoji">__ICON_SMILE__</button>
          </div>
          <button class="send-btn" id="sendBtn" type="submit" title="Send" __DISABLED__>__ICON_SEND__</button>
        </div>
      </form>
      <div class="composer-hint">Enter to send · Shift+Enter for a new line · @ to mention · # to link a channel</div>
      <div id="mentionPopup" class="mention-popup" hidden></div>
    </div>
  </main>
  <aside class="members">__MEMBERS__</aside>
</div>
<div id="ctxMenu" class="ctx-menu" hidden></div>
<div id="profilePop" class="profile-pop" hidden></div>
<div id="rolePop" class="role-pop" hidden></div>
<div id="mediaViewer" class="media-viewer" hidden>
  <div class="mv-bar"><span class="mv-name" id="mediaViewerName"></span><div class="mv-tools"><button type="button" class="mv-btn mv-zoom-out" title="Zoom out">−</button><button type="button" class="mv-btn mv-zoom-in" title="Zoom in">+</button><a class="mv-btn" id="mediaViewerDl" href="#" target="_blank" rel="noopener" title="Open original">⤓</a><button type="button" class="mv-btn mv-close" title="Close">✕</button></div></div>
  <div class="mv-stage"><img id="mediaViewerImg" alt=""></div>
</div>
<div id="emojiPicker" class="emoji-picker" hidden>
  <div class="emoji-search"><input id="emojiSearch" placeholder="Search emoji"></div>
  <div class="emoji-tabs" id="emojiTabs"></div>
  <div class="emoji-grid" id="emojiGrid"></div>
</div>
"""


def build_member_map(bot, members: list[dict]) -> dict[str, dict]:
    """Profile data keyed by user id for the chat/profile popouts."""
    member_map: dict[str, dict] = {}
    if bot.user:
        member_map[str(bot.user.id)] = {
            "id": str(bot.user.id),
            "name": str(bot.user),
            "username": getattr(bot.user, "name", "bot"),
            "global_name": None,
            "real_name": "",
            "avatar_url": str(bot.user.display_avatar.url) if bot.user.display_avatar else "",
            "status": "",
            "presence": "online",
            "roles": [],
            "joined_at": None,
            "created_at": None,
            "bot": True,
        }
    for m in members:
        member_map[str(m.get("id"))] = {
            "id": str(m.get("id")),
            "name": m.get("display_name") or m.get("name"),
            "username": m.get("name"),
            "global_name": m.get("global_name"),
            "real_name": m.get("real_name"),
            "avatar_url": m.get("avatar_url"),
            "status": m.get("status"),
            "presence": m.get("presence"),
            "roles": m.get("roles_detail") or [],
            "joined_at": m.get("joined_at"),
            "created_at": m.get("created_at"),
            "bot": bool(m.get("is_bot")),
        }
    return member_map


async def server_view(request: web.Request) -> web.Response:
    from dashboard.auth import require_staff_http
    user = await require_staff_http(request)
    bot = request.app["bot"]
    cache = request.app["cache"]
    struct = await cache.get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    members = await cache.get_or_set("members", lambda: fetch_members_snapshot(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)

    ordered = _ordered_channels(struct)
    text_channels = [(cat, ch) for cat, ch in ordered if (ch.get("type") or "") in _TEXT_TYPES]
    channel_id = request.query.get("channel") or ""
    selected = None
    for _cat, ch in ordered:
        if str(ch.get("id")) == str(channel_id):
            selected = ch
            break
    if selected is None or (selected.get("type") or "") not in _TEXT_TYPES:
        plain_text = [(cat, ch) for cat, ch in text_channels if (ch.get("type") or "") in ("text", "news", "public_thread", "private_thread", "news_thread")]
        selected = (plain_text or text_channels)[0][1] if (plain_text or text_channels) else None
    active_id = str(selected.get("id")) if selected else ""
    channel_name = (selected or {}).get("name") or "no-channel"
    channel_topic = (selected or {}).get("topic") or ""

    initial: list[dict] = []
    next_before = ""
    load_error = ""
    if selected:
        try:
            data = await fetch_channel_messages(bot, int(active_id), limit=getattr(config, "DASHBOARD_MESSAGE_PAGE_SIZE", 50))
            MESSAGE_CACHE.reconcile(active_id, list(reversed(data.get("messages") or [])))
            initial = MESSAGE_CACHE.list(active_id)
            next_before = str(initial[0]["id"]) if initial else ""
        except Exception as exc:  # noqa: BLE001
            load_error = str(exc)

    guild = struct.get("guild") or {}
    html = _SV_HTML
    replacements = {
        "__RAIL__": rail_html("serverview", guild, user),
        "__GUILD_NAME__": e(guild.get("name") or "Server"),
        "__CHANNELS__": _channels_html(ordered, active_id),
        "__MEMBERS__": _members_html(bot, struct, members),
        "__CHANNEL_NAME__": e(channel_name),
        "__CHANNEL_TOPIC__": e(channel_topic),
        "__TOPIC_STYLE__": "" if channel_topic else "display:none",
        "__DISABLED__": "" if selected else "disabled",
        "__ICON_REFRESH__": ICONS["refresh"],
        "__ICON_HOME__": ICONS["home"],
        "__ICON_PLUS__": ICONS["plus"],
        "__ICON_SMILE__": ICONS["smile"],
        "__ICON_SEND__": ICONS["send"],
    }
    for key, value in replacements.items():
        html = html.replace(key, value)

    member_map = build_member_map(bot, members)
    channels_json = [{"id": str(ch.get("id")), "name": ch.get("name")} for _c, ch in text_channels]
    roles_json = [{"id": str(r.get("id")), "name": r.get("name"), "color": r.get("color") or "#000000", "managed": bool(r.get("managed"))} for r in (struct.get("roles") or [])]
    js = render_chat_js(
        channel_id=active_id,
        guild_id=str(bot.guilds[0].id) if bot.guilds else "",
        bot_id=str(bot.user.id) if bot.user else "",
        bot_name=str(bot.user) if bot.user else "Bot",
        member_map=member_map,
        roles_json=roles_json,
        channels_json=channels_json,
        messages=initial,
        next_before=next_before,
        base_path="/server-view",
    )

    if load_error:
        html += f'<script>window.__loadError = {_js_json(load_error)};</script>'
    html += f"<style>{SV_CSS}</style><script>{js}</script>"

    return html_response(f"#{channel_name}", html, request, active="serverview", bare=True)
