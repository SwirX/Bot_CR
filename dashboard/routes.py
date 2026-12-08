"""HTTP routes for CR2 dashboard."""

from __future__ import annotations

import os
import asyncio
import json
import urllib.parse
from typing import Any

import discord
from aiohttp import web

import config
from dashboard import audit
from dashboard.actions import available_predefined_actions, send_channel_message, send_dm, send_predefined_action
from dashboard.auth import get_current_user, is_staff_user, login, logout, callback
from dashboard.cache import TTLCache
from dashboard.dmview import dm_start, dm_view
from dashboard.discord_api import (
    fetch_channel_messages,
    fetch_members_snapshot,
    fetch_server_structure,
    get_guild,
    _voice_members,
)
from dashboard.manage import (
    bot_status,
    create_channel,
    create_role,
    delete_channel,
    delete_role,
    edit_channel,
    edit_role,
    list_cogs,
    load_cog,
    reload_cog,
    run_git_pull,
    schedule_restart,
    set_member_role,
    unload_cog,
    run_command,
    enable_all_cogs,
    check_for_update,
)
from dashboard.realtime import MESSAGE_CACHE, subscribe, unsubscribe
from dashboard.serverview import server_view
from dashboard.ui import e, html_response, json_response, page


def _cache(request: web.Request) -> TTLCache:
    return request.app["cache"]


async def _require_user(request: web.Request) -> dict:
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


def _status_pill(status: str) -> str:
    cls = "ok" if status == "verified" else ("warn" if status == "pending" else "bad")
    return f'<span class="pill {cls}">{e(status)}</span>'


def _flash(request: web.Request) -> str:
    notice = request.query.get("notice")
    err = request.query.get("error")
    out = ""
    if notice:
        out += f'<div class="notice ok">{e(notice)}</div>'
    if err:
        out += f'<div class="notice err">{e(err)}</div>'
    return out


def _is_ajax(request: web.Request) -> bool:
    return request.headers.get('X-Requested-With') == 'fetch' or 'application/json' in (request.headers.get('Accept') or '')


def _respond(request: web.Request, path: str, *, ok: bool = True, notice: str = '', error: str = '', redirect: str | None = None):
    if _is_ajax(request):
        payload: dict[str, Any] = {'ok': ok}
        if ok:
            payload['notice'] = notice or 'Done'
            if redirect:
                payload['redirect'] = redirect
        else:
            payload['error'] = error or 'Error'
        return web.json_response(payload)
    params = {}
    if notice:
        params['notice'] = notice
    if error:
        params['error'] = error
    if params:
        path = path + ('&' if '?' in path else '?') + urllib.parse.urlencode(params)
    raise web.HTTPFound(location=redirect or path)


def _redir(path: str, **params):
    # legacy fallback (non-ajax callers)
    if params:
        path = path + ("&" if "?" in path else "?") + urllib.parse.urlencode(params)
    raise web.HTTPFound(location=path)


def _audit_table(items):
    if not items:
        return '<div class="muted">No actions yet.</div>'
    rows = []
    for it in items:
        actor = (it.get('actor') or {}).get('username') or (it.get('actor') or {}).get('id') or '-'
        details = e(str(it.get('details') or {}))
        rows.append(f"<tr><td class='mono'>{e(it.get('ts'))}</td><td>{e(it.get('action'))}</td><td>{e(actor)}</td><td class='mono'>{details}</td></tr>")
    return "<div class='scroll-x'><table><thead><tr><th>time</th><th>action</th><th>actor</th><th>details</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"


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
    {_flash(request)}
    <div class="section-head"><div><div class="muted">Welcome back</div><h2 style="margin:4px 0 0;font-size:22px;color:#fff;text-transform:none;letter-spacing:0">Server Overview</h2></div><div><a class="btn secondary small" href="/api/server/refresh">Refresh cache</a></div></div>
    <div class="grid cards">
      <div class="card"><h2>Guild</h2><div class="big">{e((struct.get('guild') or {}).get('name') or (guild.name if guild else 'Unavailable'))}</div><div class="muted mono">ID: {e((struct.get('guild') or {}).get('id') or (guild.id if guild else '-'))}</div></div>
      <div class="card"><h2>Members</h2><div class="big">{len(members)}</div><div class="muted">✅ {counts.get('verified',0)} verified · ⏳ {counts.get('pending',0)} pending · ❌ {counts.get('unverified',0)} unverified</div></div>
      <div class="card"><h2>Channels</h2><div class="big">{channel_count}</div><div class="muted">{len(struct.get('categories', []))} categories</div></div>
      <div class="card"><h2>Bot</h2><div class="big" style="font-size:18px">{e(str(bot.user) if bot.user else 'Unknown')}</div><div class="muted">Latency: {round(bot.latency*1000)} ms · Extensions: {len(bot.extensions)}</div></div>
    </div>
    <div class="grid" style="margin-top:16px;grid-template-columns:1.2fr .8fr">
      <div class="card"><h2>Quick controls</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <a class="btn" href="/roles">Manage Roles</a>
          <a class="btn" href="/channels">Manage Channels</a>
          <a class="btn" href="/bot">Bot Control</a>
          <a class="btn secondary" href="/messages">Messages</a>
          <a class="btn secondary" href="/actions">Actions</a>
        </div>
        <p class="muted" style="margin-top:12px">Use the sidebar to manage members, roles, channels, messages, bot extensions, and commands.</p>
      </div>
      <div class="card"><h2>Recent dashboard actions</h2>{_audit_table(audit.recent(8))}</div>
    </div>
    """
    return html_response("Overview", body, request, active="overview")


async def members_page(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    q = (request.query.get("q") or "").strip().lower()
    status = (request.query.get("status") or "all").strip().lower()
    members = await _cache(request).get_or_set("members", lambda: fetch_members_snapshot(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    filtered = []
    for m in members:
        if status != "all" and m.get("status") != status:
            continue
        hay = " ".join([m.get("id",""), m.get("name",""), m.get("display_name",""), m.get("global_name") or "", m.get("real_name",""), " ".join(m.get("roles") or []), m.get("status","")]).lower()
        if q and q not in hay:
            continue
        filtered.append(m)
    rows = []
    for m in filtered[:500]:
        roles = ", ".join(m.get("roles") or [])
        store = m.get("store") or {}
        rows.append(
            "<tr>"
            f"<td><div style='font-weight:600;color:#fff'>{e(m.get('display_name') or m.get('name'))}</div><div class='muted mono'>{e(m.get('id'))}</div><div class='muted'>@{e(m.get('name'))}</div></td>"
            f"<td>{e(m.get('real_name') or '-')}</td>"
            f"<td>{_status_pill(m.get('status','unverified'))}<div class='muted' style='margin-top:4px;font-size:12px'>record: {e(m.get('record_verified'))} · role: {e(m.get('has_verified_role'))}</div></td>"
            f"<td><div>{e(roles or '-')}</div><div class='muted' style='font-size:12px'>cell: {e(store.get('cell') or '-')} · club: {e(store.get('club_role') or '-')}</div></td>"
            f"<td class='mono'>lvl {e(store.get('level'))} · xp {e(store.get('xp'))} · msg {e(store.get('messages'))}</td>"
            "</tr>"
        )
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#fff;text-transform:none;letter-spacing:0">Members</h2><div class="muted">Cached snapshot (TTL {config.DASHBOARD_CACHE_TTL_SECONDS}s)</div></div><a class="btn secondary small" href="/api/members/refresh">Refresh</a></div>
    <div class="card">
      <form method="get" class="row" style="align-items:end">
        <div><label>Search</label><input name="q" value="{e(q)}" placeholder="name, id, real name, role..."></div>
        <div><label>Status</label>
          <select name="status">
            {''.join(f'<option value="{v}" {"selected" if status==v else ""}>{v}</option>' for v in ['all','verified','pending','unverified'])}
          </select>
        </div>
        <div style="grid-column:1/-1;display:flex;gap:8px;flex-wrap:wrap"><button class="btn" type="submit">Filter</button> <a class="btn secondary" href="/members">Reset</a></div>
      </form>
      <p class="muted">Showing {len(filtered)} member(s).</p>
      <div class="scroll-x"><table><thead><tr><th>Discord</th><th>Real name</th><th>Verification</th><th>Roles / club</th><th>Stats</th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan="5" class="muted">No members found.</td></tr>'}</tbody></table></div>
    </div>
    """
    return html_response("Members", body, request, active="members")


async def members_refresh(request: web.Request) -> web.Response:
    await _require_user(request)
    _cache(request).delete("members")
    return _respond(request, "/members", notice="Members cache refreshed.")


async def server_page(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    selected = request.query.get("channel")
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
            mark = " style='color:#fff;background:#404249'" if selected_info and ch.get("id")==selected_info.get("id") else ""
            icon = "🔊" if "voice" in (ch.get("type") or "") else "#"
            ch_links.append(f"<a href='/server?channel={e(ch['id'])}'{mark}>{icon} {e(ch['name'])} <span class='muted' style='font-size:12px'>[{e(ch['type'])}]</span></a>")
        tree.append(f"<div class='card' style='margin-bottom:10px'><h3 style='color:#fff'>{e(cat['name'])}</h3><div class='list'>{''.join(ch_links) or '<div class=\"muted\">No channels</div>'}</div></div>")
    if struct.get("uncategorized"):
        ch_links = []
        for ch in struct.get("uncategorized", []):
            mark = " style='color:#fff;background:#404249'" if selected_info and ch.get("id")==selected_info.get("id") else ""
            icon = "🔊" if "voice" in (ch.get("type") or "") else "#"
            ch_links.append(f"<a href='/server?channel={e(ch['id'])}'{mark}>{icon} {e(ch['name'])}</a>")
        tree.append(f"<div class='card'><h3>Uncategorized</h3><div class='list'>{''.join(ch_links)}</div></div>")

    detail = '<div class="card"><div class="muted">Select a channel to inspect permissions and visibility.</div></div>'
    if selected_info:
        perms = selected_info.get("permissions") or {}
        ow_rows = []
        for ow in perms.get("overwrites") or []:
            ow_rows.append(f"<tr><td>{e(ow.get('target_type'))}</td><td>{e(ow.get('target_name'))}<div class='muted mono'>{e(ow.get('target_id'))}</div></td><td class='mono'>{e(', '.join(ow.get('allow') or []) or '-')}</td><td class='mono'>{e(', '.join(ow.get('deny') or []) or '-')}</td></tr>")
        detail = f"""
        <div class="card">
          <h2>Channel</h2>
          <div style="font-size:20px;font-weight:700;color:#fff">#{e(selected_info.get('name'))}</div>
          <div class="muted mono" style="margin-top:4px">ID: {e(selected_info.get('id'))} · type: {e(selected_info.get('type'))} · category: {e((selected_cat or {}).get('name') or 'None')}</div>
          <p class="muted">{e(selected_info.get('topic') or 'No topic')}</p>
          <div class="grid cards">
            <div class="card" style="background:#232428"><h3>@everyone</h3><div class="mono muted">view: {e((perms.get('everyone') or {}).get('view_channel'))} · send: {e((perms.get('everyone') or {}).get('send_messages'))} · connect: {e((perms.get('everyone') or {}).get('connect'))}</div></div>
            <div class="card" style="background:#232428"><h3>Can view</h3><div class="muted">{e(', '.join(perms.get('can_view_roles') or []) or '-')}</div></div>
            <div class="card" style="background:#232428"><h3>Can send/connect</h3><div class="muted">Send: {e(', '.join(perms.get('can_send_roles') or []) or '-')}</div><div class="muted">Connect: {e(', '.join(perms.get('can_connect_roles') or []) or '-')}</div></div>
          </div>
          <h3 style="margin-top:14px">Overwrites</h3>
          <div class="scroll-x"><table><thead><tr><th>type</th><th>target</th><th>allow</th><th>deny</th></tr></thead><tbody>{''.join(ow_rows) or '<tr><td colspan=4 class="muted">No explicit overwrites.</td></tr>'}</tbody></table></div>
          <p style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap"><a class="btn" href="/messages?channel={e(selected_info.get('id'))}">Open messages</a><a class="btn secondary" href="/channels?edit={e(selected_info.get('id'))}">Edit channel</a></p>
        </div>
        """
    roles = struct.get('roles') or []
    role_rows = ''.join(f"<tr><td style='color:{e(r.get('color') or '#fff')}'>{e(r['name'])}</td><td class='mono muted'>{e(r['id'])}</td><td>{e(r['members_count'])}</td><td>{e('managed' if r.get('managed') else '')}</td></tr>" for r in roles[:200])
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#fff;text-transform:none;letter-spacing:0">Server Explorer</h2><div class="muted">Categories, channels and permission visibility</div></div><a class="btn secondary small" href="/api/server/refresh">Refresh</a></div>
    <div class="split">
      <div class="scroll">{''.join(tree) or '<div class="card muted">No channels found.</div>'}</div>
      <div>{detail}
        <div class="card" style="margin-top:14px"><h2>Roles</h2><div class="scroll-x"><table><thead><tr><th>name</th><th>id</th><th>members</th><th>flags</th></tr></thead><tbody>{role_rows or '<tr><td colspan=4 class=muted>None</td></tr>'}</tbody></table></div></div>
      </div>
    </div>
    """
    return html_response("Server Explorer", body, request, active="server")


async def server_refresh(request: web.Request) -> web.Response:
    await _require_user(request)
    _cache(request).delete("server")
    nxt = request.query.get("next") or "/server"
    if not nxt.startswith("/"):
        nxt = "/server"
    return _respond(request, nxt, notice="Server cache refreshed.")


async def roles_page(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    roles = struct.get("roles") or []
    q = (request.query.get("q") or "").strip().lower()
    rows = []
    for r in roles:
        if q and q not in (r.get("name","").lower() + " " + r.get("id","")):
            continue
        rows.append(
            "<tr>"
            f"<td><div style='font-weight:600;color:{e(r.get('color') or '#fff')}'>{e(r['name'])}</div><div class='muted mono'>{e(r['id'])}</div></td>"
            f"<td>{e(r.get('members_count'))}</td>"
            f"<td>{'yes' if r.get('hoist') else 'no'}</td>"
            f"<td>{'yes' if r.get('mentionable') else 'no'}</td>"
            f"<td>{'managed' if r.get('managed') else ''}</td>"
            f"<td><form method='post' action='/roles/delete' onsubmit=\"return confirm('Delete role {e(r['name'])}?')\" style='display:inline'><input type='hidden' name='role_id' value='{e(r['id'])}'><button class='btn danger small' type='submit'>Delete</button></form></td>"
            "</tr>"
        )
    role_options = ''.join(f"<option value='{e(r['id'])}'>{e(r['name'])}</option>" for r in roles if not r.get('managed'))
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#fff;text-transform:none;letter-spacing:0">Roles</h2><div class="muted">Create, edit, delete and assign roles</div></div><a class="btn secondary small" href="/api/server/refresh?next=/roles">Refresh</a></div>
    <div class="grid" style="grid-template-columns:1fr 1fr;gap:16px">
      <div class="card">
        <h2>Create role</h2>
        <form method="post" action="/roles/create">
          <label>Name</label><input name="name" placeholder="New role name" required>
          <div class="row" style="margin-top:10px">
            <div><label>Color (hex)</label><input name="color" placeholder="#5865F2" value="#99aab5"></div>
            <div style="display:flex;gap:14px;align-items:end;padding-bottom:8px">
              <label style="display:flex;gap:6px;align-items:center;margin:0;text-transform:none"><input type="checkbox" name="hoist" value="1" style="width:auto"> Hoist</label>
              <label style="display:flex;gap:6px;align-items:center;margin:0;text-transform:none"><input type="checkbox" name="mentionable" value="1" style="width:auto"> Mentionable</label>
            </div>
          </div>
          <div style="margin-top:12px"><button class="btn" type="submit">Create role</button></div>
        </form>
      </div>
      <div class="card">
        <h2>Edit role</h2>
        <form method="post" action="/roles/edit">
          <label>Role</label><select name="role_id">{role_options or '<option value="">No roles</option>'}</select>
          <label style="margin-top:10px">New name (leave blank to keep)</label><input name="name" placeholder="New name">
          <div class="row" style="margin-top:10px">
            <div><label>Color (hex)</label><input name="color" placeholder="#5865F2"></div>
            <div style="display:flex;gap:14px;align-items:end;padding-bottom:8px">
              <label style="display:flex;gap:6px;align-items:center;margin:0;text-transform:none"><input type="checkbox" name="hoist" value="1" style="width:auto"> Hoist</label>
              <label style="display:flex;gap:6px;align-items:center;margin:0;text-transform:none"><input type="checkbox" name="mentionable" value="1" style="width:auto"> Mentionable</label>
            </div>
          </div>
          <div style="margin-top:12px"><button class="btn" type="submit">Save changes</button></div>
        </form>
      </div>
      <div class="card">
        <h2>Assign / remove role for member</h2>
        <form method="post" action="/roles/member">
          <label>User ID</label><input name="user_id" data-user-pick="1" placeholder="Search by name, nickname, or ID..." required>
          <label style="margin-top:10px">Role</label><select name="role_id">{role_options or '<option value="">No roles</option>'}</select>
          <label style="margin-top:10px">Action</label>
          <select name="action"><option value="add">Add role</option><option value="remove">Remove role</option></select>
          <div style="margin-top:12px"><button class="btn" type="submit">Apply</button></div>
        </form>
      </div>
      <div class="card">
        <h2>Notes</h2>
        <ul class="muted">
          <li>Managed roles (bot/integration roles) cannot be edited/deleted here.</li>
          <li>Role hierarchy still applies: the bot can only manage roles below its highest role.</li>
          <li>Use the Members page to find user IDs.</li>
        </ul>
      </div>
    </div>
    <div class="card" style="margin-top:16px">
      <form method="get" class="row" style="align-items:end;margin-bottom:10px"><div><label>Filter roles</label><input name="q" value="{e(q)}" placeholder="role name or id"></div><div><button class="btn secondary" type="submit">Filter</button></div></form>
      <div class="scroll-x"><table><thead><tr><th>Role</th><th>Members</th><th>Hoist</th><th>Mentionable</th><th>Flags</th><th></th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan=6 class="muted">No roles.</td></tr>'}</tbody></table></div>
    </div>
    """
    return html_response("Roles", body, request, active="roles")


async def role_create(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        res = await create_role(request.app["bot"], name=str(data.get("name") or ""), color=str(data.get("color") or "#99aab5"),
                                hoist=str(data.get("hoist") or "") == "1", mentionable=str(data.get("mentionable") or "") == "1", actor=user)
        _cache(request).delete("server")
        return _respond(request, "/roles", notice=f"Role created: {res.get('name')} ({res.get('role_id')})")
    except Exception as exc:
        return _respond(request, "/roles", ok=False, error=str(exc))
    return web.Response(text="")


async def role_edit(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        await edit_role(request.app["bot"], role_id=int(str(data.get("role_id") or "0")),
                        name=str(data.get("name") or "") or None,
                        color=str(data.get("color") or "") or None,
                        hoist=str(data.get("hoist") or "") == "1" if data.get("hoist") else None,
                        mentionable=str(data.get("mentionable") or "") == "1" if data.get("mentionable") else None,
                        actor=user)
        _cache(request).delete("server")
        return _respond(request, "/roles", notice="Role updated.")
    except Exception as exc:
        return _respond(request, "/roles", ok=False, error=str(exc))
    return web.Response(text="")


async def role_delete(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        res = await delete_role(request.app["bot"], role_id=int(str(data.get("role_id") or "0")), actor=user)
        _cache(request).delete("server")
        return _respond(request, "/roles", notice=f"Role deleted: {res.get('name')}")
    except Exception as exc:
        return _respond(request, "/roles", ok=False, error=str(exc))
    return web.Response(text="")


async def role_member(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        await set_member_role(request.app["bot"], user_id=int(str(data.get("user_id") or "0")),
                              role_id=int(str(data.get("role_id") or "0")), action=str(data.get("action") or "add"), actor=user)
        _cache(request).delete("members")
        return _respond(request, "/roles", notice="Member role updated.")
    except Exception as exc:
        return _respond(request, "/roles", ok=False, error=str(exc))
    return web.Response(text="")


async def channels_page(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    guild = get_guild(bot)
    categories = struct.get("categories") or []
    cat_options = '<option value="">(none)</option>' + ''.join(f"<option value='{e(c['id'])}'>{e(c['name'])}</option>" for c in categories)
    all_ch = []
    for cat in categories:
        for ch in cat.get("channels", []):
            all_ch.append((cat.get('name'), ch))
    for ch in struct.get("uncategorized") or []:
        all_ch.append(("Uncategorized", ch))
    rows = []
    for cat_name, ch in all_ch:
        icon = "🔊" if "voice" in (ch.get('type') or '') else ("📁" if ch.get('type') == 'category' else "#")
        rows.append(
            "<tr style='cursor:pointer' onclick=\"location.href='/channels/view?channel={e(ch['id'])}'\">"
            f"<td><div style='font-weight:600;color:#f2f3f5'>{icon} {e(ch.get('name'))}</div><div class='muted mono'>{e(ch.get('id'))}</div></td>"
            f"<td>{e(ch.get('type'))}</td>"
            f"<td>{e(cat_name)}</td>"
            f"<td class='muted'>{e((ch.get('topic') or '')[:80])}</td>"
            f"<td onclick=\"event.stopPropagation()\"><form method='post' action='/channels/delete' onsubmit=\"return confirm('Delete channel {e(ch.get('name'))}?')\" style='display:inline'><input type='hidden' name='channel_id' value='{e(ch['id'])}'><button class='btn danger small' type='submit'>Delete</button></form></td>"
            "</tr>"
        )
    ch_options = ''.join(f"<option value='{e(ch['id'])}'>{e(ch['name'])} ({e(ch['type'])})</option>" for _, ch in all_ch)
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#fff;text-transform:none;letter-spacing:0">Channels</h2><div class="muted">Create, edit, delete channels and categories</div></div><a class="btn secondary small" href="/api/server/refresh?next=/channels">Refresh</a></div>
    <div class="grid" style="grid-template-columns:1fr 1fr;gap:16px">
      <div class="card">
        <h2>Create channel</h2>
        <form method="post" action="/channels/create">
          <label>Name</label><input name="name" placeholder="new-channel" required>
          <div class="row" style="margin-top:10px">
            <div><label>Type</label><select name="kind"><option value="text">Text</option><option value="voice">Voice</option><option value="category">Category</option></select></div>
            <div><label>Category</label><select name="category_id">{cat_options}</select></div>
          </div>
          <label style="margin-top:10px">Topic (text channels)</label><input name="topic" placeholder="Optional topic">
          <div style="margin-top:12px"><button class="btn" type="submit">Create</button></div>
        </form>
      </div>
      <div class="card">
        <h2>How to edit</h2>
        <p class="muted">Click a channel in the list below to open its details page, edit its name/topic, view permissions, or delete it.</p>
        <p class="muted">You can also open any channel in <a href="/server-view">Server View</a> to read and send messages as the bot.</p>
      </div>
    </div>
    <div class="card" style="margin-top:16px">
      <h2>All channels</h2>
      <div class="scroll-x"><table><thead><tr><th>Channel</th><th>Type</th><th>Category</th><th>Topic</th><th></th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan=5 class="muted">No channels.</td></tr>'}</tbody></table></div>
    </div>
    """
    return html_response("Channels", body, request, active="channels")


async def channel_create(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        cat_raw = str(data.get("category_id") or "").strip()
        cat_id = int(cat_raw) if cat_raw else None
        res = await create_channel(request.app["bot"], name=str(data.get("name") or ""), kind=str(data.get("kind") or "text"), category_id=cat_id, topic=str(data.get("topic") or ""), actor=user)
        _cache(request).delete("server")
        return _respond(request, "/channels", notice=f"Channel created: {res.get('name')}")
    except Exception as exc:
        return _respond(request, "/channels", ok=False, error=str(exc))
    return web.Response(text="")


async def channel_edit(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        await edit_channel(request.app["bot"], channel_id=int(str(data.get("channel_id") or "0")),
                           name=str(data.get("name") or "") or None,
                           topic=str(data.get("topic") or "") if data.get("topic") is not None else None,
                           actor=user)
        _cache(request).delete("server")
        return _respond(request, "/channels", notice="Channel updated.")
    except Exception as exc:
        return _respond(request, "/channels", ok=False, error=str(exc))
    return web.Response(text="")


async def channel_delete(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        res = await delete_channel(request.app["bot"], channel_id=int(str(data.get("channel_id") or "0")), actor=user)
        _cache(request).delete("server")
        return _respond(request, "/channels", notice=f"Channel deleted: {res.get('name')}")
    except Exception as exc:
        return _respond(request, "/channels", ok=False, error=str(exc))
    return web.Response(text="")


async def bot_page(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    st = bot_status(bot)
    cogs = await list_cogs(bot)
    rows = []
    for c in cogs:
        loaded = c["loaded"]
        pill = '<span class="pill ok">loaded</span>' if loaded else '<span class="pill neutral">not loaded</span>'
        actions = ""
        if loaded:
            actions += f"<form method='post' action='/bot/cog/reload' style='display:inline'><input type='hidden' name='ext' value='{e(c['name'])}'><button class='btn small secondary' type='submit'>Reload</button></form> "
            actions += f"<form method='post' action='/bot/cog/unload' style='display:inline' onsubmit=\"return confirm('Unload {e(c['name'])}?')\"><input type='hidden' name='ext' value='{e(c['name'])}'><button class='btn small danger' type='submit'>Unload</button></form>"
        else:
            actions += f"<form method='post' action='/bot/cog/load' style='display:inline'><input type='hidden' name='ext' value='{e(c['name'])}'><button class='btn small' type='submit'>Load</button></form>"
        rows.append(f"<tr><td class='mono'>{e(c['name'])}</td><td>{pill}</td><td style='white-space:nowrap'>{actions}</td></tr>")

    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#fff;text-transform:none;letter-spacing:0">Bot Control</h2><div class="muted">Manage extensions, restart, and update the bot</div></div></div>
    <div class="grid cards">
      <div class="card"><h2>Status</h2><div class="big" style="font-size:18px">{e(st.get('user') or 'Unknown')}</div><div class="muted">Ready: {e(st.get('is_ready'))} · Latency: {e(st.get('latency_ms'))} ms · Guilds: {e(st.get('guilds'))}</div></div>
      <div class="card"><h2>Loaded</h2><div class="big">{len(st.get('extensions') or [])}</div><div class="muted">extensions loaded</div></div>
      <div class="card"><h2>Cogs</h2><div class="big">{len(st.get('cogs') or [])}</div><div class="muted">cog classes active</div></div>
    </div>
    <div class="grid" style="margin-top:16px;grid-template-columns:1fr 1fr;gap:16px">
      <div class="card">
        <h2>Restart / Update</h2>
        <p class="muted">Restart restarts the systemd service (<span class="mono">bot-cr.service</span>). Update runs <span class="mono">git pull --ff-only</span> in the bot repo.</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <form method="post" action="/bot/check-update"><button class="btn secondary" type="submit">Check for updates</button></form>
          <form method="post" action="/bot/restart" onsubmit="return confirm('Restart the bot service now?')"><button class="btn danger" type="submit">Restart bot</button></form>
          <form method="post" action="/bot/update"><button class="btn secondary" type="submit">Git pull (update)</button></form>
          <form method="post" action="/bot/update-restart" onsubmit="return confirm('Pull latest code and restart the bot?')"><button class="btn" type="submit">Update + Restart</button></form>
        </div>
        <p class="muted" style="margin-top:10px">After restart the dashboard will reconnect within a few seconds.</p>
      </div>
      <div class="card">
        <h2>Load extension manually</h2>
        <form method="post" action="/bot/cog/load">
          <label>Extension name</label>
          <input name="ext" placeholder="e.g. modules.dashboard or cogs.giveaway">
          <div style="margin-top:10px"><button class="btn" type="submit">Load</button></div>
        </form>
        <p class="muted" style="margin-top:10px">Use this for extensions not listed below.</p>
      </div>
    </div>
    <div class="card" style="margin-top:16px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:10px">
        <h2 style="margin:0">Extensions / Cogs</h2>
        <form method="post" action="/bot/cog/enable-all"><button class="btn small" type="submit">Enable all cogs</button></form>
      </div>
      <div class="scroll-x"><table><thead><tr><th>Extension</th><th>Status</th><th>Actions</th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan=3 class="muted">No extensions found.</td></tr>'}</tbody></table></div>
    </div>
    """
    return html_response("Bot Control", body, request, active="bot")


async def bot_cog_action(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    ext = str(data.get("ext") or "").strip()
    action = request.match_info.get("action")
    try:
        if action == "reload":
            await reload_cog(request.app["bot"], ext, actor=user)
            msg = f"Reloaded {ext}"
        elif action == "unload":
            await unload_cog(request.app["bot"], ext, actor=user)
            msg = f"Unloaded {ext}"
        elif action == "load":
            await load_cog(request.app["bot"], ext, actor=user)
            msg = f"Loaded {ext}"
        elif action == "enable-all":
            res = await enable_all_cogs(request.app["bot"], actor=user)
            loaded = res.get('loaded') or []
            errs = res.get('errors') or []
            msg = f"Loaded {len(loaded)} extension(s)." + (f" Errors: {len(errs)}" if errs else "")
            return _respond(request, "/bot", notice=msg)
        else:
            raise ValueError("Unknown action")
        return _respond(request, "/bot", notice=msg)
    except Exception as exc:
        return _respond(request, "/bot", ok=False, error=f"{ext}: {exc}")
    return web.Response(text="")


async def bot_restart(request: web.Request) -> web.Response:
    user = await _require_user(request)
    audit.log("restart_bot", user, {"service": "bot-cr.service"})
    schedule_restart()
    return _respond(request, "/bot", notice="Restart scheduled (service will restart in ~1s).")


async def bot_update(request: web.Request) -> web.Response:
    user = await _require_user(request)
    repo_dir = os.path.dirname(os.path.dirname(__file__))
    res = run_git_pull(repo_dir)
    audit.log("git_pull", user, {"ok": res.get("ok"), "code": res.get("code")})
    if res.get("ok"):
        out = (res.get("stdout") or "").strip() or "Already up to date."
        return _respond(request, "/bot", notice=f"Git pull OK: {out[:300]}")
    else:
        err = (res.get("stderr") or res.get("error") or res.get("stdout") or "unknown error").strip()
        return _respond(request, "/bot", ok=False, error=f"Git pull failed: {err[:300]}")
    return web.Response(text="")


async def bot_update_restart(request: web.Request) -> web.Response:
    user = await _require_user(request)
    repo_dir = os.path.dirname(os.path.dirname(__file__))
    res = run_git_pull(repo_dir)
    audit.log("git_pull_restart", user, {"ok": res.get("ok"), "code": res.get("code")})
    schedule_restart()
    if res.get("ok"):
        out = (res.get("stdout") or "").strip() or "Already up to date."
        return _respond(request, "/bot", notice=f"Git pull: {out[:200]} — restart scheduled.")
    else:
        err = (res.get("stderr") or res.get("error") or res.get("stdout") or "unknown error").strip()
        return _respond(request, "/bot", ok=False, error=f"Git pull issue: {err[:200]} — restart still scheduled.")
    return web.Response(text="")



async def commands_page(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    from dashboard.manage import get_command_perm, _load_command_perms
    perms_data = _load_command_perms().get("commands") or {}
    selected = request.query.get("cmd") or ""
    rows = []
    for cmd in bot.tree.walk_commands():
        if isinstance(cmd, discord.app_commands.Group):
            continue
        qualified = cmd.qualified_name
        desc = getattr(cmd, "description", "") or ""
        rows.append({"name": f"/{qualified}", "key": qualified, "type": "slash", "description": desc})
    for cmd in bot.commands:
        rows.append({"name": f"{config.PREFIX}{cmd.qualified_name}", "key": f"prefix:{cmd.qualified_name}", "type": "prefix", "description": (cmd.help or cmd.brief or "")[:120]})
    rows.sort(key=lambda x: (x["type"], x["name"]))
    if not selected and rows:
        selected = rows[0]["key"]

    list_html = []
    for r in rows:
        active = " active" if r["key"] == selected else ""
        p = perms_data.get(r["key"]) or {}
        badges = []
        if p.get("disabled"):
            badges.append('<span class="pill bad">disabled</span>')
        if p.get("allowed_roles") or p.get("allowed_users"):
            badges.append('<span class="pill ok">custom</span>')
        badge_html = " ".join(badges)
        list_html.append(f"<a class='ch-item{active}' href='/commands?cmd={e(r['key'])}' style='justify-content:space-between'><span><span class='mono' style='color:#f2f3f5'>{e(r['name'])}</span> <span class='muted' style='font-size:12px'>{e(r['type'])}</span></span>{badge_html}</a>")

    # detail
    detail = '<div class="muted">Select a command from the list.</div>'
    if selected:
        sel = next((r for r in rows if r["key"] == selected), None)
        p = perms_data.get(selected) or {"allowed_roles": [], "allowed_users": [], "disabled": False}
        # roles for checkboxes
        guild = get_guild(bot)
        role_items = []
        if guild:
            for role in sorted(guild.roles, key=lambda r: r.position, reverse=True):
                if role.name == "@everyone":
                    continue
                checked = " checked" if str(role.id) in [str(x) for x in (p.get("allowed_roles") or [])] else ""
                role_items.append(f"<label style='display:flex;gap:8px;align-items:center;margin:6px 0;text-transform:none;color:#dbdee1;font-size:14px;font-weight:400'><input type='checkbox' name='allowed_roles' value='{e(role.id)}' style='width:auto'{checked}> <span style='color:{e(str(role.color))}'>{e(role.name)}</span> <span class='muted mono'>{e(role.id)}</span></label>")
        allowed_users = ", ".join(str(x) for x in (p.get("allowed_users") or []))
        disabled_checked = " checked" if p.get("disabled") else ""
        cmd_name = e(sel["name"] if sel else selected)
        desc = e((sel or {}).get("description") or "")
        detail = f"""
        <div class="card">
          <h2>Command</h2>
          <div style="font-size:20px;font-weight:700;color:#f2f3f5" class="mono">{cmd_name}</div>
          <div class="muted" style="margin-top:4px">{desc or 'No description'}</div>
          <div class="muted mono" style="margin-top:4px">key: {e(selected)}</div>
        </div>
        <div class="card" style="margin-top:16px">
          <h2>Access rules</h2>
          <p class="muted" style="margin-top:0">Configure who can use this command. These settings are saved to the dashboard permissions file (<span class="mono">data/dashboard_command_perms.json</span>). Enforcement in bot runtime can be wired to this file (UI/storage ready; runtime hook can be added next).</p>
          <form method="post" action="/commands/save">
            <input type="hidden" name="cmd" value="{e(selected)}">
            <label style="display:flex;gap:8px;align-items:center;margin:10px 0;text-transform:none;color:#dbdee1;font-size:14px"><input type="checkbox" name="disabled" value="1" style="width:auto"{disabled_checked}> Disable this command in dashboard config</label>
            <label style="margin-top:12px">Allowed roles (if any selected, only these roles + custom users)</label>
            <div style="max-height:260px;overflow:auto;background:#1e1f22;border-radius:4px;padding:8px 10px">{''.join(role_items) or '<div class="muted">No roles found.</div>'}</div>
            <label style="margin-top:12px">Allowed user IDs (comma or space separated)</label>
            <input name="allowed_users" data-user-pick="1" data-user-pick-multi="1" value="{e(allowed_users)}" placeholder="e.g. 123456789012345678, 234567890123456789">
            <p class="muted" style="font-size:12px;margin-top:6px">Custom user IDs here get permission to use this command without needing a role (dashboard permission record).</p>
            <div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap">
              <button class="btn" type="submit">Save permissions</button>
            </div>
          </form>
        </div>
        <div class="card" style="margin-top:16px">
          <h2>Run from dashboard</h2>
          <p class="muted">For commands that can be safely triggered from the dashboard, use the Actions/Bot/Server View pages. Direct arbitrary command execution is limited to safe built-in actions.</p>
        </div>
        """

    admin_ids = ", ".join(str(x) for x in sorted(getattr(config, 'BOT_ADMIN_USER_IDS', set()) or []))
    leader_roles = ", ".join(getattr(config, 'LEADER_ROLES', []) or [])
    _cg = get_guild(bot)
    _console_channels = list(_cg.text_channels) if _cg else []
    console_channel_opts = ''.join(f'<option value="{e(c.id)}">#{e(c.name)}</option>' for c in _console_channels) or '<option value="">No text channels</option>'
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#f2f3f5;text-transform:none;letter-spacing:0">Commands</h2><div class="muted">Select a command to view and edit its access rules</div></div></div>
    <div class="card" style="margin-bottom:16px">
      <h2>Run a command</h2>
      <p class="muted" style="margin-top:0">Runs a prefix command as the bot account. Your permissions are checked as if you typed it, and the bot replies in the selected channel.</p>
      <form data-console="1" data-console-target="consoleOut" data-noajax="1" action="/commands/run">
        <div class="row">
          <div><label>Channel</label><select name="channel_id">{console_channel_opts}</select></div>
          <div><label>Command</label><input name="content" placeholder="e.g. {e(config.PREFIX)}help or ping"></div>
        </div>
        <div style="margin-top:10px"><button class="btn" type="submit">Run command</button></div>
      </form>
      <pre id="consoleOut" class="mono" style="margin-top:12px;min-height:40px">Output will appear here…</pre>
    </div>
    <div class="split" style="grid-template-columns:340px 1fr">
      <div class="card" style="padding:8px;max-height:calc(100vh - 180px);overflow:auto">
        <div style="padding:8px 8px 4px 8px;font-size:12px;font-weight:700;color:#949ba4;text-transform:uppercase">Commands ({len(rows)})</div>
        {''.join(list_html) or '<div class="muted" style="padding:8px">No commands found.</div>'}
      </div>
      <div style="min-width:0">{detail}</div>
    </div>
    <div class="card" style="margin-top:16px">
      <h2>Global access config (read-only)</h2>
      <div class="kv">
        <div class="k">Bot admin user IDs</div><div class="mono">{e(admin_ids) or '<span class="muted">(none)</span>'}</div>
        <div class="k">Leader roles</div><div>{e(leader_roles) or '<span class="muted">(none)</span>'}</div>
        <div class="k">President / VP roles</div><div>{e(getattr(config,'ROLE_PRESIDENT',''))} / {e(getattr(config,'ROLE_VICE_PRESIDENT',''))}</div>
        <div class="k">Bot dev/admin roles</div><div>{e(getattr(config,'ROLE_BOT_DEVELOPER',''))} / {e(getattr(config,'ROLE_BOT_ADMIN',''))}</div>
      </div>
    </div>
    """
    return html_response("Commands", body, request, active="commands")


async def commands_save(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    cmd = str(data.get("cmd") or "").strip()
    if not cmd:
        return _respond(request, "/commands", ok=False, error="Missing command key")
    allowed_roles = [str(x) for x in data.getall("allowed_roles", [])]
    raw_users = str(data.get("allowed_users") or "")
    allowed_users = [x.strip() for x in raw_users.replace(",", " ").split() if x.strip()]
    disabled = str(data.get("disabled") or "") == "1"
    from dashboard.manage import set_command_perm
    set_command_perm(cmd, allowed_roles=allowed_roles, allowed_users=allowed_users, disabled=disabled, actor=user)
    return _respond(request, f"/commands?cmd={urllib.parse.quote(cmd)}", notice=f"Saved permissions for {cmd}.")
async def audit_page(request: web.Request) -> web.Response:
    await _require_user(request)
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#fff;text-transform:none;letter-spacing:0">Audit log</h2><div class="muted">Recent dashboard actions</div></div></div>
    <div class="card">{_audit_table(audit.recent(200))}</div>
    """
    return html_response("Audit", body, request, active="audit")


async def api_health(request: web.Request) -> web.Response:
    return json_response({"ok": True, "status": "alive"})


async def api_ready(request: web.Request) -> web.Response:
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



async def bot_check_update(request: web.Request) -> web.Response:
    await _require_user(request)
    repo_dir = os.path.dirname(os.path.dirname(__file__))
    res = check_for_update(repo_dir)
    if not res.get("ok"):
        return _respond(request, "/bot", ok=False, error=f"Update check failed: {res.get('error','unknown')}")
    if res.get("update_available"):
        msg = f"Update available: {res.get('branch')} is behind {res.get('upstream')} by {res.get('behind')} commit(s) (local {res.get('local')}, remote {res.get('remote')})."
    else:
        msg = f"Up to date: {res.get('branch')} @ {res.get('local')}" + (f" (ahead {res.get('ahead')})" if res.get('ahead') else "")
    return _respond(request, "/bot", notice=msg)

async def messages_page(request: web.Request) -> web.Response:
    await _require_user(request)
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
            return await fetch_channel_messages(bot, int(channel_id), limit=getattr(config, 'DASHBOARD_MESSAGE_PAGE_SIZE', 50), before=before)
        try:
            data = await _cache(request).get_or_set(cache_key, loader, ttl=min(120, config.DASHBOARD_CACHE_TTL_SECONDS))
        except Exception as exc:
            error = str(exc)
    options_html = ''.join(f'<option value="{e(cid)}" {"selected" if cid==channel_id else ""}>{e(label)}</option>' for cid,label in opts)
    msgs_html = '<div class="muted" style="padding:16px">Select a channel and click Load messages. Messages are fetched on demand and cached briefly.</div>'
    if error:
        msgs_html = f'<div class="notice err">{e(error)}</div>'
    if data:
        items = []
        for m in reversed(data.get("messages") or []):
            items.append(_discord_msg_html(m))
        more = ''
        if data.get('next_before'):
            more = f"<div style='padding:12px 16px'><a class='btn secondary small' href='/messages?channel={e(channel_id)}&before={e(data.get('next_before'))}&load=1'>Load older messages</a></div>"
        ch = data.get('channel') or {}
        msgs_html = f"<div class='muted' style='padding:8px 16px'>#{e(ch.get('name'))} · {len(data.get('messages') or [])} message(s)</div><div style='background:#313338;border-radius:8px;padding:8px 0'>{''.join(items)}</div>{more}"
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><h2 style="margin:0;font-size:22px;color:#f2f3f5;text-transform:none;letter-spacing:0">Messages</h2><div class="muted">On-demand message viewer</div></div></div>
    <div class="card">
      <form method="get" class="row" style="align-items:end">
        <div><label>Channel</label><select name="channel">{options_html or '<option value="">No text channels</option>'}</select></div>
        <div><label>&nbsp;</label><input type="hidden" name="load" value="1"><button class="btn" type="submit">Load messages</button></div>
      </form>
    </div>
    <div style="margin-top:14px">{msgs_html}</div>
    """
    return html_response("Messages", body, request, active="messages")

def _channel_options(struct):
    opts = []
    for cat in struct.get("categories", []):
        for ch in cat.get("channels", []):
            if ch.get("type") in ("text", "news", "public_thread", "private_thread", "news_thread", "voice", "stage_voice"):
                opts.append((ch.get("id"), f"{cat.get('name')} / #{ch.get('name')}"))
    for ch in struct.get("uncategorized", []):
        if ch.get("type") in ("text", "news", "public_thread", "private_thread", "news_thread", "voice", "stage_voice"):
            opts.append((ch.get("id"), f"# {ch.get('name')}"))
    return opts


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
          <textarea name="content" data-mention="1" placeholder="Type message as the bot..."></textarea>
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
          <label>User ID</label><input name="user_id" data-user-pick="1" placeholder="Search by name, nickname, or ID...">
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




async def commands_run(request: web.Request) -> web.Response:
    user = await _require_user(request)
    bot = request.app["bot"]
    data = await request.post()
    guild = get_guild(bot)
    try:
        if guild is None:
            raise ValueError("Guild not available")
        cid = int(str(data.get("channel_id") or "0"))
        channel = guild.get_channel(cid) or bot.get_channel(cid)
        if channel is None:
            raise ValueError("Channel not found")
        member = guild.get_member(int(user["id"])) or await guild.fetch_member(int(user["id"]))
        res = await run_command(bot, channel=channel, member=member, content=str(data.get("content") or ""))
        output = res.get("output") or "Command ran (no captured output)."
        return json_response({"ok": True, "notice": f"Ran {config.PREFIX}{res.get('command')}", "output": output})
    except Exception as exc:
        return json_response({"ok": False, "error": str(exc)}, status=400)


def setup_routes(app: web.Application) -> None:
    app.router.add_get("/healthz", api_health)
    app.router.add_get("/events", events)
    app.router.add_get("/api/live", api_live)
    app.router.add_get("/readyz", api_ready)
    app.router.add_get("/login", login)
    app.router.add_get("/auth/callback", callback)
    app.router.add_get("/logout", logout)
    app.router.add_get("/", index)
    app.router.add_get("/members", members_page)
    app.router.add_get("/api/members/refresh", members_refresh)
    app.router.add_get("/server", server_page)
    app.router.add_get("/api/server/refresh", server_refresh)
    app.router.add_get("/roles", roles_page)
    app.router.add_post("/roles/create", role_create)
    app.router.add_post("/roles/edit", role_edit)
    app.router.add_post("/roles/delete", role_delete)
    app.router.add_post("/roles/member", role_member)
    app.router.add_get("/channels", channels_page)
    app.router.add_get("/channels/view", channel_view)
    app.router.add_post("/channels/create", channel_create)
    app.router.add_post("/channels/edit", channel_edit)
    app.router.add_post("/channels/delete", channel_delete)
    app.router.add_get("/server-view", server_view)
    app.router.add_get("/api/messages", api_messages)
    app.router.add_get("/api/members", api_members)
    app.router.add_get("/api/members/search", api_members_search)
    app.router.add_post("/api/send-message", api_send_message)
    app.router.add_post("/api/react", api_react)
    app.router.add_post("/api/edit-message", api_edit_message)
    app.router.add_post("/api/delete-message", api_delete_message)
    app.router.add_post("/api/pin-message", api_pin_message)
    app.router.add_get("/dm-view", dm_view)
    app.router.add_post("/dm-start", dm_start)
    app.router.add_get("/messages", messages_page)
    app.router.add_get("/actions", actions_page)
    app.router.add_post("/actions/send-message", action_send_message)
    app.router.add_post("/actions/send-predefined", action_send_predefined)
    app.router.add_post("/actions/send-dm", action_send_dm)
    app.router.add_get("/bot", bot_page)
    app.router.add_post("/bot/cog/{action}", bot_cog_action)
    app.router.add_post("/bot/restart", bot_restart)
    app.router.add_post("/bot/update", bot_update)
    app.router.add_post("/bot/update-restart", bot_update_restart)
    app.router.add_post("/bot/check-update", bot_check_update)
    app.router.add_get("/commands", commands_page)
    app.router.add_post("/commands/save", commands_save)
    app.router.add_post("/commands/run", commands_run)
    app.router.add_get("/audit", audit_page)


async def channel_view(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    struct = await _cache(request).get_or_set("server", lambda: fetch_server_structure(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    cid = request.query.get("channel") or ""
    # find channel
    found = None
    found_cat = None
    for cat in struct.get("categories", []):
        for ch in cat.get("channels", []):
            if ch.get("id") == cid:
                found, found_cat = ch, cat
                break
    if not found:
        for ch in struct.get("uncategorized", []):
            if ch.get("id") == cid:
                found = ch
                break
    if not found:
        return _respond(request, "/channels", ok=False, error="Channel not found")
    perms = found.get("permissions") or {}
    ow_rows = []
    for ow in perms.get("overwrites") or []:
        ow_rows.append(f"<tr><td>{e(ow.get('target_type'))}</td><td>{e(ow.get('target_name'))}<div class='muted mono'>{e(ow.get('target_id'))}</div></td><td class='mono'>{e(', '.join(ow.get('allow') or []) or '-')}</td><td class='mono'>{e(', '.join(ow.get('deny') or []) or '-')}</td></tr>")
    body = f"""
    {_flash(request)}
    <div class="section-head"><div><a class='muted' href='/channels'>← Channels</a><h2 style="margin:6px 0 0;font-size:22px;color:#f2f3f5;text-transform:none;letter-spacing:0">#{e(found.get('name'))}</h2><div class='muted mono'>{e(found.get('id'))} · {e(found.get('type'))} · {e((found_cat or {}).get('name') or 'Uncategorized')}</div></div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><a class="btn secondary" href="/server-view?channel={e(found.get('id'))}">Open in Server View</a><a class="btn secondary" href="/messages?channel={e(found.get('id'))}&load=1">Messages</a></div></div>
    <div class="grid" style="grid-template-columns:1fr 1fr;gap:16px">
      <div class="card">
        <h2>Edit channel</h2>
        <form method="post" action="/channels/edit">
          <input type="hidden" name="channel_id" value="{e(found.get('id'))}">
          <label>Name</label><input name="name" value="{e(found.get('name'))}">
          <label style="margin-top:10px">Topic</label><textarea name="topic" placeholder="Channel topic">{e(found.get('topic') or '')}</textarea>
          <div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap"><button class="btn" type="submit">Save changes</button></div>
        </form>
        <form method="post" action="/channels/delete" style="margin-top:10px" onsubmit="return confirm('Delete this channel?')">
          <input type="hidden" name="channel_id" value="{e(found.get('id'))}">
          <button class="btn danger" type="submit">Delete channel</button>
        </form>
      </div>
      <div class="card">
        <h2>Visibility / Permissions</h2>
        <div class="kv">
          <div class="k">View (@everyone)</div><div>{e((perms.get('everyone') or {}).get('view_channel'))}</div>
          <div class="k">Send (@everyone)</div><div>{e((perms.get('everyone') or {}).get('send_messages'))}</div>
          <div class="k">Connect (@everyone)</div><div>{e((perms.get('everyone') or {}).get('connect'))}</div>
        </div>
        <h3 style="margin-top:14px">Can view</h3><div class="muted">{e(', '.join(perms.get('can_view_roles') or []) or '-')}</div>
        <h3 style="margin-top:10px">Can send</h3><div class="muted">{e(', '.join(perms.get('can_send_roles') or []) or '-')}</div>
      </div>
    </div>
    <div class="card" style="margin-top:16px">
      <h2>Permission overwrites</h2>
      <div class="scroll-x"><table><thead><tr><th>Type</th><th>Target</th><th>Allow</th><th>Deny</th></tr></thead><tbody>{''.join(ow_rows) or '<tr><td colspan=4 class="muted">No overwrites.</td></tr>'}</tbody></table></div>
    </div>
    """
    return html_response(f"#{found.get('name')}", body, request, active="channels")


def _discord_msg_html(m: dict) -> str:
    a = m.get("author") or {}
    name = e(a.get("display_name") or a.get("name") or "Unknown")
    avatar = a.get("avatar_url") or ""
    if avatar:
        av = f'<img class="msg-av" src="{e(avatar)}" alt="">'
    else:
        initial = e(((a.get("display_name") or a.get("name") or "?")[:1]).upper())
        av = f'<div class="msg-av ph">{initial}</div>'
    ts = e((m.get("created_at") or "")[:19].replace("T", " "))
    content = e(m.get("content") or "")
    atts = ""
    for x in (m.get("attachments") or []):
        url = x.get("url") or ""
        fn = e(x.get("filename") or "attachment")
        if any(fn.lower().endswith(ext) for ext in [".png",".jpg",".jpeg",".gif",".webp"]):
            atts += f'<div style="margin-top:8px"><a href="{e(url)}" target="_blank"><img src="{e(url)}" alt="{fn}" style="max-width:min(400px,100%);max-height:300px;border-radius:4px;display:block"></a></div>'
        else:
            atts += f'<div style="margin-top:6px"><a href="{e(url)}" target="_blank">📎 {fn}</a></div>'
    embeds = ""
    if m.get("embeds_count"):
        embeds = f'<div class="muted" style="font-size:12px;margin-top:4px">[{e(m.get("embeds_count"))} embed(s)]</div>'
    mid = e(m.get("id") or "")
    return f"""<div class="msg" data-msg-id="{mid}">
  {av}
  <div style="min-width:0;flex:1">
    <div class="msg-head"><span class="msg-name">{name}</span><span class="msg-time">{ts}</span></div>
    <div class="msg-body">{content or '<span class="muted" style="font-style:italic">(no text content)</span>'}</div>
    {atts}{embeds}
    <div style="margin-top:6px;display:flex;gap:6px;align-items:center;flex-wrap:wrap">
      <button class="btn secondary small" type="button" onclick="quickReact('{mid}','👍')">👍</button>
      <button class="btn secondary small" type="button" onclick="quickReact('{mid}','✅')">✅</button>
      <button class="btn secondary small" type="button" onclick="quickReact('{mid}','❤️')">❤️</button>
      <button class="btn secondary small" type="button" onclick="promptReact('{mid}')">+ React</button>
    </div>
  </div>
</div>"""



async def api_messages(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    channel_id = request.query.get("channel") or ""
    before = request.query.get("before")
    refresh = request.query.get("refresh") == "1"
    if not channel_id:
        return json_response({"ok": False, "error": "channel is required"}, status=400)
    try:
        cid = int(channel_id)
        if before:
            data = await fetch_channel_messages(bot, cid, limit=getattr(config, "DASHBOARD_MESSAGE_PAGE_SIZE", 50), before=before)
            older = list(reversed(data["messages"]))
            MESSAGE_CACHE.seed(cid, older)
            return json_response({"ok": True, "channel": data["channel"], "messages": older, "next_before": data["next_before"]})
        if refresh or not MESSAGE_CACHE.has(cid):
            data = await fetch_channel_messages(bot, cid, limit=getattr(config, "DASHBOARD_MESSAGE_PAGE_SIZE", 50))
            latest = list(reversed(data["messages"]))
            MESSAGE_CACHE.reconcile(cid, latest)
        msgs = MESSAGE_CACHE.list(cid)
        next_before = str(msgs[0]["id"]) if msgs else None
        return json_response({"ok": True, "messages": msgs, "next_before": next_before})
    except Exception as exc:
        return json_response({"ok": False, "error": str(exc)}, status=400)


async def api_live(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    guild = get_guild(bot)
    voice: dict[str, list] = {}
    presence: dict[str, str] = {}
    if guild is not None:
        for ch in list(guild.voice_channels) + list(guild.stage_channels):
            voice[str(ch.id)] = _voice_members(ch)
        for m in guild.members:
            if not m.bot:
                presence[str(m.id)] = str(m.status)
    return json_response({"ok": True, "voice": voice, "presence": presence})


async def events(request: web.Request) -> web.StreamResponse:
    await _require_user(request)
    response = web.StreamResponse(status=200, headers={
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    })
    await response.prepare(request)
    queue = subscribe()
    try:
        await response.write(b"retry: 3000\n\n")
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=20)
            except asyncio.TimeoutError:
                await response.write(b": ping\n\n")
                continue
            payload = json.dumps(event, ensure_ascii=False, default=str)
            await response.write(f"event: {event.get('type', 'message')}\ndata: {payload}\n\n".encode())
    except (ConnectionResetError, asyncio.CancelledError):
        pass
    finally:
        unsubscribe(queue)
    return response


async def api_members_search(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    q = (request.query.get("q") or "").strip().lower()
    members = await _cache(request).get_or_set("members", lambda: fetch_members_snapshot(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    out = []
    for m in members:
        hay = " ".join([str(m.get("id") or ""), str(m.get("name") or ""), str(m.get("display_name") or ""), str(m.get("global_name") or ""), str(m.get("real_name") or ""), str(m.get("nick") or "")]).lower()
        if q and q not in hay:
            continue
        out.append({
            "id": m.get("id"),
            "name": m.get("display_name") or m.get("name"),
            "username": m.get("name"),
            "global_name": m.get("global_name"),
            "real_name": m.get("real_name"),
            "status": m.get("status"),
            "avatar_url": m.get("avatar_url"),
        })
        if len(out) >= 20:
            break
    return json_response({"ok": True, "members": out})

async def api_members(request: web.Request) -> web.Response:
    await _require_user(request)
    bot = request.app["bot"]
    members = await _cache(request).get_or_set("members", lambda: fetch_members_snapshot(bot), ttl=config.DASHBOARD_CACHE_TTL_SECONDS)
    out = []
    for m in members[:500]:
        out.append({"id": m.get("id"), "name": m.get("display_name") or m.get("name"), "username": m.get("name"), "status": m.get("status"), "avatar_url": m.get("avatar_url"), "roles": (m.get("roles") or [])[:3], "bot": m.get("is_bot")})
    return json_response({"ok": True, "members": out})

async def api_send_message(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        cid = int(str(data.get("channel_id", "0")))
        content = str(data.get("content") or "")
        allow_everyone = str(data.get("allow_everyone") or "") == "1"
        reply_raw = str(data.get("reply_to") or "").strip()
        reply_to = int(reply_raw) if reply_raw.isdigit() else None
        attachment = None
        upload = data.get("file")
        if upload is not None and getattr(upload, "file", None) is not None:
            raw = upload.file.read()
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError("File too large (max 8MB)")
            attachment = {"data": raw, "filename": upload.filename or "upload.bin"}
        res = await send_channel_message(request.app["bot"], channel_id=cid, content=content, actor=user,
                                         allow_everyone=allow_everyone, reply_to=reply_to, attachment=attachment)
        return json_response({"ok": True, "notice": "Message sent.", "message_id": res.get("message_id")})
    except Exception as exc:
        return json_response({"ok": False, "error": str(exc)}, status=400)


async def _fetch_owned_message(request: web.Request, data) -> tuple[Any, Any]:
    bot = request.app["bot"]
    cid = int(str(data.get("channel_id", "0")))
    mid = int(str(data.get("message_id", "0")))
    channel = bot.get_channel(cid)
    if channel is None:
        channel = await bot.fetch_channel(cid)
    msg = await channel.fetch_message(mid)
    if not bot.user or msg.author.id != bot.user.id:
        raise ValueError("Only messages sent by this bot can be changed from the dashboard")
    return channel, msg


async def api_edit_message(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        _channel, msg = await _fetch_owned_message(request, data)
        content = str(data.get("content") or "")
        if not content.strip():
            content = None
            if not msg.attachments:
                raise ValueError("Message content is empty")
        await msg.edit(content=content)
        audit.log("edit_message", user, {"message_id": str(msg.id)})
        return json_response({"ok": True, "notice": "Message edited."})
    except Exception as exc:
        return json_response({"ok": False, "error": str(exc)}, status=400)


async def api_delete_message(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        _channel, msg = await _fetch_owned_message(request, data)
        await msg.delete()
        audit.log("delete_message", user, {"message_id": str(data.get("message_id"))})
        return json_response({"ok": True, "notice": "Message deleted."})
    except Exception as exc:
        return json_response({"ok": False, "error": str(exc)}, status=400)


async def api_pin_message(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        bot = request.app["bot"]
        cid = int(str(data.get("channel_id", "0")))
        mid = int(str(data.get("message_id", "0")))
        channel = bot.get_channel(cid)
        if channel is None:
            channel = await bot.fetch_channel(cid)
        msg = await channel.fetch_message(mid)
        if msg.pinned:
            await msg.unpin()
            notice = "Message unpinned."
        else:
            await msg.pin()
            notice = "Message pinned."
        audit.log("pin_message", user, {"message_id": str(mid), "pinned": not msg.pinned})
        return json_response({"ok": True, "notice": notice})
    except Exception as exc:
        return json_response({"ok": False, "error": str(exc)}, status=400)


async def api_react(request: web.Request) -> web.Response:
    user = await _require_user(request)
    data = await request.post()
    try:
        cid = int(str(data.get("channel_id", "0")))
        mid = int(str(data.get("message_id", "0")))
        emoji = str(data.get("emoji") or "").strip()
        if not emoji:
            raise ValueError("Emoji is required")
        bot = request.app["bot"]
        channel = bot.get_channel(cid)
        if channel is None:
            channel = await bot.fetch_channel(cid)
        msg = await channel.fetch_message(mid)
        await msg.add_reaction(emoji)
        audit.log("add_reaction", user, {"channel_id": str(cid), "message_id": str(mid), "emoji": emoji})
        return json_response({"ok": True, "notice": f"Reaction added: {emoji}"})
    except Exception as exc:
        return json_response({"ok": False, "error": str(exc)}, status=400)
