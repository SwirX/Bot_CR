"""HTTP routes for CR2 dashboard."""

from __future__ import annotations

import urllib.parse
from typing import Any

import discord
from aiohttp import web

import config
from dashboard import audit
from dashboard.actions import available_predefined_actions, send_channel_message, send_dm, send_predefined_action
from dashboard.auth import get_current_user, is_staff_user, login, logout, callback
from dashboard.cache import TTLCache
from dashboard.discord_api import (
    channel_permissions_view,
    fetch_channel_messages,
    fetch_members_snapshot,
    fetch_server_structure,
    get_guild,
)
from dashboard.ui import e, html_response, json_response, page


def _cache(request: web.Request) -> TTLCache:
    return request.app["cache"]


async def _require_user(request: web.Request) -> dict:
    user = await get_current_user(request)
    if not user:
        nxt = urllib.parse.quote(str(request.rel_url))
        raise web.HTTPFound(location=f"/login?next={nxt}")
    # refresh staff status defensively
    allowed, reason = await is_staff_user(request.app["bot"], int(user["id"]))
    if not allowed:
        raise web.HTTPForbidden(text=f"Access denied: {reason}")
    user = {**user, "is_staff": True, "staff_reason": reason}
    request["user"] = user
    return user


def _status_pill(status: str) -> str:
    cls = "ok" if status == "verified" else ("warn" if status == "pending" else "bad")
    return f'<span class="pill {cls}">{e(status)}</span>'


async def index(request: web.Request) -> web.Response:
    user = await _require_user(request)
    bot = request.app["bot"]
    guild = get_guild(bot)
    members = await _cache(request).get_or_set("members", lambda: fetch_members_snapshot(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    counts = {"verified": 0, "pending": 0, "unverified": 0}
    for m in members:
        counts[m.get("status", "unverified")] = counts.get(m.get("status", "unverified"), 0) + 1
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    channel_count = sum(len(c.get("channels", [])) for c in struct.get("categories", [])) + len(struct.get("uncategorized", []))
    body = f"""
    <h1>Overview</h1>
    <div class="grid cards">
      <div class="card"><div class="muted">Guild</div><h2>{e((struct.get('guild') or {}).get('name') or (guild.name if guild else 'Unavailable'))}</h2><div class="muted mono">ID: {e((struct.get('guild') or {}).get('id') or (guild.id if guild else '-'))}</div></div>
      <div class="card"><div class="muted">Members (cached view)</div><h2>{len(members)}</h2><div>✅ verified: {counts.get('verified',0)} · ⏳ pending: {counts.get('pending',0)} · ❌ unverified: {counts.get('unverified',0)}</div></div>
      <div class="card"><div class="muted">Channels/Categories</div><h2>{channel_count}</h2><div>{len(struct.get('categories', []))} categories</div></div>
      <div class="card"><div class="muted">Bot</div><h2>{e(str(bot.user) if bot.user else 'Unknown')}</h2><div class="muted">Latency: {round(bot.latency*1000)} ms</div></div>
    </div>
    <div class="grid" style="margin-top:14px;grid-template-columns:1fr 1fr">
      <div class="card"><h2>What this dashboard can do</h2>
        <ul>
          <li>View members and verification status (verified / pending / unverified).</li>
          <li>Explore server categories/channels and role permission visibility/usage.</li>
          <li>Load channel messages on demand (cached, never auto-scraped).</li>
          <li>Send messages as the bot with mention/tag support.</li>
          <li>Send predefined action buttons (e.g. verification/onboarding info request).</li>
        </ul>
      </div>
      <div class="card"><h2>Recent dashboard actions</h2>
        {_audit_table(audit.recent(8))}
      </div>
    </div>
    """
    return html_response("Overview", body, request, active="overview")


def _audit_table(items):
    if not items:
        return '<div class="muted">No actions yet.</div>'
    rows = []
    for it in items:
        actor = (it.get('actor') or {}).get('username') or (it.get('actor') or {}).get('id') or '-'
        details = e(str(it.get('details') or {}))
        rows.append(f"<tr><td class='mono'>{e(int(it.get('ts',0)))}</td><td>{e(it.get('action'))}</td><td>{e(actor)}</td><td class='mono'>{details}</td></tr>")
    return "<table><thead><tr><th>ts</th><th>action</th><th>actor</th><th>details</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


async def members_page(request: web.Request) -> web.Response:
    user = await _require_user(request)
    bot = request.app["bot"]
    q = (request.query.get("q") or "").strip().lower()
    status = (request.query.get("status") or "all").strip().lower()
    members = await _cache(request).get_or_set("members", lambda: fetch_members_snapshot(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    filtered = []
    for m in members:
        if status != "all" and m.get("status") != status:
            continue
        hay = " ".join([
            m.get("id",""), m.get("name",""), m.get("display_name",""), m.get("global_name") or "",
            m.get("real_name",""), " ".join(m.get("roles") or []), m.get("status","")
        ]).lower()
        if q and q not in hay:
            continue
        filtered.append(m)
    rows = []
    for m in filtered[:500]:
        roles = ", ".join(m.get("roles") or [])
        store = m.get("store") or {}
        rows.append(
            "<tr>"
            f"<td><div><strong>{e(m.get('display_name') or m.get('name'))}</strong></div><div class='muted mono'>{e(m.get('id'))}</div><div class='muted'>@{e(m.get('name'))}</div></td>"
            f"<td>{e(m.get('real_name') or '-')}</td>"
            f"<td>{_status_pill(m.get('status','unverified'))}<div class='muted'>record: {e(m.get('record_verified'))} · role: {e(m.get('has_verified_role'))} · temp: {e(m.get('has_temp_role'))}</div></td>"
            f"<td><div>{e(roles or '-')}</div><div class='muted'>cell: {e(store.get('cell') or '-')} · club: {e(store.get('club_role') or '-')}</div></td>"
            f"<td class='mono'>lvl {e(store.get('level'))} · xp {e(store.get('xp'))} · msg {e(store.get('messages'))}</td>"
            "</tr>"
        )
    body = f"""
    <h1>Members</h1>
    <div class="card">
      <form method="get" class="row" style="align-items:end">
        <div><label>Search</label><input name="q" value="{e(q)}" placeholder="name, id, real name, role..."></div>
        <div><label>Status</label>
          <select name="status">
            {''.join(f'<option value="{v}" {"selected" if status==v else ""}>{v}</option>' for v in ['all','verified','pending','unverified'])}
          </select>
        </div>
        <div style="grid-column:1/-1"><button class="btn" type="submit">Filter</button> <a class="btn secondary" href="/members">Reset</a> <a class="btn secondary" href="/api/members/refresh">Refresh cache</a></div>
      </form>
      <p class="muted">Showing {len(filtered)} member(s) (cached snapshot, TTL {config.DASHBOARD_CACHE_TTL_SECONDS}s). Verified = has verified role or store verified flag; pending = temp/unverified role state.</p>
      <div class="scroll"><table><thead><tr><th>Discord</th><th>Real name</th><th>Verification</th><th>Roles / club</th><th>Stats</th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan="5" class="muted">No members found.</td></tr>'}</tbody></table></div>
    </div>
    """
    return html_response("Members", body, request, active="members")


async def members_refresh(request: web.Request) -> web.Response:
    await _require_user(request)
    _cache(request).delete("members")
    raise web.HTTPFound(location="/members")


async def server_page(request: web.Request) -> web.Response:
    user = await _require_user(request)
    bot = request.app["bot"]
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    selected = request.query.get("channel")
    # build channel index
    def all_channels():
        for cat in struct.get("categories", []):
            for ch in cat.get("channels", []):
                yield cat, ch
        for ch in struct.get("uncategorized", []):
            yield None, ch
    selected_info = None
    selected_cat = None
    for cat, ch in all_channels():
        if selected and ch.get("id") == selected:
            selected_info = ch
            selected_cat = cat
            break

    tree = []
    for cat in struct.get("categories", []):
        ch_links = []
        for ch in cat.get("channels", []):
            mark = " <span class='muted'>(selected)</span>" if selected_info and ch.get("id")==selected_info.get("id") else ""
            ch_links.append(f"<a href='/server?channel={e(ch['id'])}'>{e(ch['name'])} <span class='muted'>[{e(ch['type'])}]</span>{mark}</a>")
        tree.append(f"<div class='card'><h3>{e(cat['name'])}</h3><div class='list'>{''.join(ch_links) or '<div class=\"muted\">No channels</div>'}</div></div>")
    if struct.get("uncategorized"):
        ch_links = []
        for ch in struct.get("uncategorized", []):
            mark = " <span class='muted'>(selected)</span>" if selected_info and ch.get("id")==selected_info.get("id") else ""
            ch_links.append(f"<a href='/server?channel={e(ch['id'])}'>{e(ch['name'])} <span class='muted'>[{e(ch['type'])}]</span>{mark}</a>")
        tree.append(f"<div class='card'><h3>Uncategorized</h3><div class='list'>{''.join(ch_links)}</div></div>")

    detail = '<div class="card"><div class="muted">Select a channel to inspect its permissions and visibility.</div></div>'
    if selected_info:
        perms = selected_info.get("permissions") or {}
        ow_rows = []
        for ow in perms.get("overwrites") or []:
            ow_rows.append(f"<tr><td>{e(ow.get('target_type'))}</td><td>{e(ow.get('target_name'))}<div class='muted mono'>{e(ow.get('target_id'))}</div></td><td class='mono'>{e(', '.join(ow.get('allow') or []) or '-')}</td><td class='mono'>{e(', '.join(ow.get('deny') or []) or '-')}</td></tr>")
        detail = f"""
        <div class="card">
          <h2>#{e(selected_info.get('name'))} <span class="muted">[{e(selected_info.get('type'))}]</span></h2>
          <div class="muted mono">ID: {e(selected_info.get('id'))} · Category: {e((selected_cat or {}).get('name') or 'None')}</div>
          <p>{e(selected_info.get('topic') or '')}</p>
          <div class="grid cards">
            <div class="card"><h3>@everyone</h3><pre class="mono">{e(perms.get('everyone') or {})}</pre></div>
            <div class="card"><h3>Can view</h3><div>{e(', '.join(perms.get('can_view_roles') or []) or '-')}</div></div>
            <div class="card"><h3>Can send / connect</h3><div><strong>Send:</strong> {e(', '.join(perms.get('can_send_roles') or []) or '-')}</div><div><strong>Connect:</strong> {e(', '.join(perms.get('can_connect_roles') or []) or '-')}</div></div>
          </div>
          <h3 style="margin-top:12px">Overwrites (who can see/use it)</h3>
          <div class="scroll"><table><thead><tr><th>type</th><th>target</th><th>allow</th><th>deny</th></tr></thead><tbody>{''.join(ow_rows) or '<tr><td colspan=4 class="muted">No explicit overwrites.</td></tr>'}</tbody></table></div>
          <p style="margin-top:10px"><a class="btn" href="/messages?channel={e(selected_info.get('id'))}">Open on-demand messages</a></p>
        </div>
        """

    roles = struct.get('roles') or []
    role_rows = ''.join(f"<tr><td>{e(r['name'])}</td><td class='mono'>{e(r['id'])}</td><td>{e(r['members_count'])}</td><td>{e('managed' if r.get('managed') else '')}</td></tr>" for r in roles[:200])
    body = f"""
    <h1>Server Explorer</h1>
    <p><a class="btn secondary" href="/api/server/refresh">Refresh cache</a></p>
    <div class="split">
      <div class="scroll">{''.join(tree) or '<div class="card muted">No channels found.</div>'}</div>
      <div>{detail}
        <div class="card" style="margin-top:14px"><h2>Roles</h2><div class="scroll"><table><thead><tr><th>name</th><th>id</th><th>members</th><th>flags</th></tr></thead><tbody>{role_rows or '<tr><td colspan=4 class=muted>None</td></tr>'}</tbody></table></div></div>
      </div>
    </div>
    """
    return html_response("Server Explorer", body, request, active="server")


async def server_refresh(request: web.Request) -> web.Response:
    await _require_user(request)
    _cache(request).delete("server")
    raise web.HTTPFound(location="/server")


def _channel_options(struct):
    opts = []
    for cat in struct.get("categories", []):
        for ch in cat.get("channels", []):
            if ch.get("type") in ("text", "news", "public_thread", "private_thread", "news_thread"):
                opts.append((ch.get("id"), f"{cat.get('name')} / #{ch.get('name')}"))
    for ch in struct.get("uncategorized", []):
        if ch.get("type") in ("text", "news", "public_thread", "private_thread", "news_thread"):
            opts.append((ch.get("id"), f"# {ch.get('name')}"))
    return opts


async def messages_page(request: web.Request) -> web.Response:
    user = await _require_user(request)
    bot = request.app["bot"]
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    opts = _channel_options(struct)
    channel_id = request.query.get("channel") or (opts[0][0] if opts else "")
    before = request.query.get("before")
    load = request.query.get("load") == "1"
    data = None
    error = None
    if load and channel_id:
        cache_key = f"msgs:{channel_id}:{before or 'latest'}"
        async def loader():
            return await fetch_channel_messages(bot, int(channel_id), limit=config.DASHBOARD_MESSAGE_PAGE_SIZE, before=before)
        try:
            data = await _cache(request).get_or_set(cache_key, loader, ttl=min(120, config.DASHBOARD_CACHE_TTL_SECONDS))
        except Exception as exc:
            error = str(exc)
    options_html = ''.join(f'<option value="{e(cid)}" {"selected" if cid==channel_id else ""}>{e(label)}</option>' for cid,label in opts)
    msgs_html = '<div class="muted">Select a channel and click Load messages (on-demand, cached). Nothing is preloaded.</div>'
    if error:
        msgs_html = f'<div class="card"><span class="pill bad">error</span> {e(error)}</div>'
    if data:
        items = []
        for m in data.get("messages", []):
            a = m.get("author") or {}
            atts = ''.join(f'<div><a href="{e(x.get("url"))}" target="_blank">{e(x.get("filename"))}</a></div>' for x in (m.get("attachments") or []))
            items.append(
                "<div class='card'>"
                f"<div><strong>{e(a.get('display_name') or a.get('name'))}</strong> <span class='muted mono'>@{e(a.get('name'))} · {e(a.get('id'))}</span></div>"
                f"<div class='muted mono'>{e(m.get('created_at'))} · msg {e(m.get('id'))}</div>"
                f"<div style='margin-top:6px'>{e(m.get('content') or '') or '<span class=\"muted\">(no text content)</span>'}</div>"
                f"{atts}<div class='muted'>embeds: {e(m.get('embeds_count'))} · mentions: {e(len(m.get('mentions') or []))} users, {e(len(m.get('role_mentions') or []))} roles · everyone: {e(m.get('mention_everyone'))}</div>"
                "</div>"
            )
        more = ''
        if data.get('next_before'):
            more = f"<p><a class='btn secondary' href='/messages?channel={e(channel_id)}&before={e(data.get('next_before'))}&load=1'>Load older messages</a></p>"
        ch = data.get('channel') or {}
        msgs_html = f"<div class='muted'>Channel: #{e(ch.get('name'))} ({e(ch.get('id'))}) · loaded {len(data.get('messages') or [])} message(s) on demand.</div>" + ''.join(items) + more
    body = f"""
    <h1>Messages (on-demand)</h1>
    <div class="card">
      <form method="get" class="row" style="align-items:end">
        <div><label>Channel</label><select name="channel">{options_html or '<option value="">No text channels</option>'}</select></div>
        <div><label>&nbsp;</label><input type="hidden" name="load" value="1"><button class="btn" type="submit">Load messages</button></div>
      </form>
      <p class="muted">Messages are fetched only when you click Load and cached briefly to reduce API usage. They are not loaded automatically.</p>
    </div>
    <div class="grid" style="margin-top:14px">{msgs_html}</div>
    """
    return html_response("Messages", body, request, active="messages")


async def actions_page(request: web.Request) -> web.Response:
    user = await _require_user(request)
    bot = request.app["bot"]
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    opts = _channel_options(struct)
    options_html = ''.join(f'<option value="{e(cid)}">{e(label)}</option>' for cid,label in opts)
    predefined = available_predefined_actions(bot)
    predefined_opts = ''.join(f'<option value="{e(a["id"])}">{e(a["label"])}</option>' for a in predefined)
    predefined_desc = ''.join(f"<li><strong>{e(a['label'])}</strong> <span class='mono'>({e(a['id'])})</span>: {e(a['description'])}</li>" for a in predefined)
    notice = e(request.query.get("notice") or "")
    err = e(request.query.get("error") or "")
    flash = (f'<div class="card"><span class="pill ok">ok</span> {notice}</div>' if notice else '') + (f'<div class="card"><span class="pill bad">error</span> {err}</div>' if err else '')
    body = f"""
    <h1>Actions (send as bot)</h1>
    {flash}
    <div class="grid" style="grid-template-columns:1fr 1fr;gap:14px">
      <div class="card">
        <h2>Send message to channel</h2>
        <form method="post" action="/actions/send-message">
          <label>Channel</label><select name="channel_id">{options_html}</select>
          <label style="margin-top:8px;display:block">Message (supports Discord mentions/tags like &lt;@id&gt;, &lt;@&amp;roleId&gt;, #channel; @everyone/@here only if checked)</label>
          <textarea name="content" placeholder="Type message as the bot..."></textarea>
          <label style="display:block;margin-top:8px"><input type="checkbox" name="allow_everyone" value="1" style="width:auto"> Allow @everyone/@here</label>
          <div style="margin-top:10px"><button class="btn" type="submit">Send as bot</button></div>
        </form>
      </div>
      <div class="card">
        <h2>Send predefined action button</h2>
        <p class="muted">Posts a persistent button that triggers a predefined flow (e.g. ask user to enter verification info).</p>
        <ul>{predefined_desc}</ul>
        <form method="post" action="/actions/send-predefined">
          <label>Channel</label><select name="channel_id">{options_html}</select>
          <label style="margin-top:8px;display:block">Action</label><select name="action_id">{predefined_opts}</select>
          <label style="margin-top:8px;display:block">Optional message text</label>
          <textarea name="message" placeholder="Leave empty for default message"></textarea>
          <div style="margin-top:10px"><button class="btn" type="submit">Send action button</button></div>
        </form>
      </div>
      <div class="card">
        <h2>Send DM as bot</h2>
        <form method="post" action="/actions/send-dm">
          <label>User ID</label><input name="user_id" placeholder="Discord user ID">
          <label style="margin-top:8px;display:block">Message</label>
          <textarea name="content" placeholder="DM content"></textarea>
          <div style="margin-top:10px"><button class="btn" type="submit">Send DM</button></div>
        </form>
        <p class="muted">DMs only work if the user can receive DMs from the bot/server.</p>
      </div>
      <div class="card">
        <h2>Notes</h2>
        <ul>
          <li>Messages are sent by the bot account with its current permissions.</li>
          <li>Use role/user IDs for precise tagging (e.g. <span class="mono">&lt;@123&gt;</span>, <span class="mono">&lt;@&amp;456&gt;</span>).</li>
          <li>On-demand message viewing is in the Messages tab; server visibility/permissions in Server Explorer.</li>
        </ul>
      </div>
    </div>
    """
    return html_response("Actions", body, request, active="actions")


def _redir(path: str, **params):
    if params:
        path = path + ("&" if "?" in path else "?") + urllib.parse.urlencode(params)
    raise web.HTTPFound(location=path)


async def action_send_message(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        cid = int(str(data.get("channel_id", "0")))
        content = str(data.get("content") or "")
        allow_everyone = str(data.get("allow_everyone") or "") == "1"
        res = await send_channel_message(request.app["bot"], channel_id=cid, content=content, actor=user, allow_everyone=allow_everyone)
        _redir("/actions", notice=f"Message sent to channel {res.get('channel_id')} (id {res.get('message_id')}).")
    except Exception as exc:
        _redir("/actions", error=str(exc))
    return web.Response(text="")


async def action_send_predefined(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        cid = int(str(data.get("channel_id", "0")))
        action_id = str(data.get("action_id") or "")
        message = str(data.get("message") or "")
        res = await send_predefined_action(request.app["bot"], channel_id=cid, action_id=action_id, message=message, actor=user)
        _redir("/actions", notice=f"Predefined action '{res.get('action_id')}' sent (message {res.get('message_id')}).")
    except Exception as exc:
        _redir("/actions", error=str(exc))
    return web.Response(text="")


async def action_send_dm(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        uid = int(str(data.get("user_id", "0")))
        content = str(data.get("content") or "")
        res = await send_dm(request.app["bot"], user_id=uid, content=content, actor=user)
        _redir("/actions", notice=f"DM sent to user {res.get('user_id')} (message {res.get('message_id')}).")
    except Exception as exc:
        _redir("/actions", error=str(exc))
    return web.Response(text="")


async def audit_page(request: web.Request) -> web.Response:
    await _require_user(request)
    body = f"""
    <h1>Audit log</h1>
    <div class="card"><p class="muted">Recent dashboard actions (in-memory, latest first).</p>{_audit_table(audit.recent(200))}</div>
    """
    return html_response("Audit", body, request, active="audit")


async def api_health(request: web.Request) -> web.Response:
    """Liveness probe: verifies dashboard event loop responsiveness."""
    return json_response({"ok": True, "status": "alive"})


async def api_ready(request: web.Request) -> web.Response:
    """Readiness probe: checks bot gateway connectivity and database availability."""
    bot = request.app["bot"]
    is_ready = bot.is_ready()
    db = getattr(bot, "db", None)
    db_alive = await db.ping() if db else False

    payload = {
        "ok": bool(is_ready and db_alive),
        "gateway_ready": is_ready,
        "db_connected": db_alive,
        "latency_ms": round(bot.latency * 1000, 1) if is_ready else None,
        "user": str(bot.user) if bot.user else None,
    }
    status = 200 if (is_ready and db_alive) else 503
    return json_response(payload, status=status)


def setup_routes(app: web.Application) -> None:
    app.router.add_get("/healthz", api_health)
    app.router.add_get("/readyz", api_ready)
    app.router.add_get("/login", login)
    app.router.add_get("/auth/callback", callback)
    app.router.add_get("/logout", logout)
    app.router.add_get("/", index)
    app.router.add_get("/members", members_page)
    app.router.add_get("/api/members/refresh", members_refresh)
    app.router.add_get("/server", server_page)
    app.router.add_get("/api/server/refresh", server_refresh)
    app.router.add_get("/messages", messages_page)
    app.router.add_get("/actions", actions_page)
    app.router.add_post("/actions/send-message", action_send_message)
    app.router.add_post("/actions/send-predefined", action_send_predefined)
    app.router.add_post("/actions/send-dm", action_send_dm)
    app.router.add_get("/audit", audit_page)
