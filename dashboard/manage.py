"""Server/bot management actions for the dashboard."""

from __future__ import annotations

import asyncio
import os
import subprocess
from typing import Any

import discord

import config
from dashboard import audit
from dashboard.discord_api import get_guild


async def list_cogs(bot) -> list[dict[str, Any]]:
    loaded = set(bot.extensions.keys())
    # also show available modules from modules/ folder
    available = []
    modules_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "modules")
    try:
        for name in sorted(os.listdir(modules_dir)):
            path = os.path.join(modules_dir, name)
            if not os.path.isdir(path):
                continue
            if name.startswith("_"):
                continue
            # check for __init__.py or cog.py
            if os.path.exists(os.path.join(path, "__init__.py")) or os.path.exists(os.path.join(path, "cog.py")):
                ext = f"modules.{name}"
                available.append(ext)
    except Exception:
        pass
    # also cogs.* legacy
    cogs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "cogs")
    try:
        for name in sorted(os.listdir(cogs_dir)):
            if name.endswith('.py') and not name.startswith('_'):
                available.append(f"cogs.{name[:-3]}")
    except Exception:
        pass
    # unique
    all_exts = sorted(set(available) | loaded)
    out = []
    for ext in all_exts:
        out.append({"name": ext, "loaded": ext in loaded})
    return out


async def reload_cog(bot, ext: str, actor=None) -> dict:
    if ext not in bot.extensions:
        await bot.load_extension(ext)
        action = "load_extension"
    else:
        await bot.reload_extension(ext)
        action = "reload_extension"
    audit.log(action, actor, {"extension": ext})
    return {"ok": True, "action": action, "extension": ext}


async def unload_cog(bot, ext: str, actor=None) -> dict:
    if ext not in bot.extensions:
        raise ValueError(f"Extension not loaded: {ext}")
    await bot.unload_extension(ext)
    audit.log("unload_extension", actor, {"extension": ext})
    return {"ok": True, "action": "unload_extension", "extension": ext}


async def load_cog(bot, ext: str, actor=None) -> dict:
    if ext in bot.extensions:
        raise ValueError(f"Extension already loaded: {ext}")
    await bot.load_extension(ext)
    audit.log("load_extension", actor, {"extension": ext})
    return {"ok": True, "action": "load_extension", "extension": ext}


async def create_role(bot, *, name: str, color: str = "#99aab5", hoist: bool = False, mentionable: bool = False, actor=None) -> dict:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    name = (name or "").strip()
    if not name:
        raise ValueError("Role name is required")
    colour = discord.Colour.default()
    if color:
        c = color.strip().lstrip('#')
        try:
            colour = discord.Colour(int(c, 16))
        except Exception:
            colour = discord.Colour.default()
    role = await guild.create_role(name=name, colour=colour, hoist=hoist, mentionable=mentionable, reason=f"Dashboard by {actor.get('username') if actor else 'unknown'}")
    audit.log("create_role", actor, {"role_id": str(role.id), "name": name})
    return {"ok": True, "role_id": str(role.id), "name": name}


async def edit_role(bot, *, role_id: int, name: str | None = None, color: str | None = None, hoist: bool | None = None, mentionable: bool | None = None, actor=None) -> dict:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    role = guild.get_role(role_id)
    if role is None:
        raise ValueError("Role not found")
    kwargs: dict[str, Any] = {}
    if name is not None and name.strip():
        kwargs["name"] = name.strip()
    if color is not None:
        c = color.strip().lstrip('#')
        try:
            kwargs["colour"] = discord.Colour(int(c, 16))
        except Exception:
            pass
    if hoist is not None:
        kwargs["hoist"] = bool(hoist)
    if mentionable is not None:
        kwargs["mentionable"] = bool(mentionable)
    if not kwargs:
        raise ValueError("No changes provided")
    kwargs["reason"] = f"Dashboard by {actor.get('username') if actor else 'unknown'}"
    await role.edit(**kwargs)
    audit.log("edit_role", actor, {"role_id": str(role_id), "changes": {k: str(v) for k, v in kwargs.items() if k != 'reason'}})
    return {"ok": True, "role_id": str(role_id)}


async def delete_role(bot, *, role_id: int, actor=None) -> dict:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    role = guild.get_role(role_id)
    if role is None:
        raise ValueError("Role not found")
    name = role.name
    await role.delete(reason=f"Dashboard by {actor.get('username') if actor else 'unknown'}")
    audit.log("delete_role", actor, {"role_id": str(role_id), "name": name})
    return {"ok": True, "role_id": str(role_id), "name": name}


async def set_member_role(bot, *, user_id: int, role_id: int, action: str, actor=None) -> dict:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    member = guild.get_member(user_id)
    if member is None:
        member = await guild.fetch_member(user_id)
    role = guild.get_role(role_id)
    if role is None:
        raise ValueError("Role not found")
    if action == "add":
        await member.add_roles(role, reason=f"Dashboard by {actor.get('username') if actor else 'unknown'}")
    elif action == "remove":
        await member.remove_roles(role, reason=f"Dashboard by {actor.get('username') if actor else 'unknown'}")
    else:
        raise ValueError("Invalid action")
    audit.log(f"{action}_role", actor, {"user_id": str(user_id), "role_id": str(role_id), "role": role.name})
    return {"ok": True}


async def create_channel(bot, *, name: str, kind: str = "text", category_id: int | None = None, topic: str = "", actor=None) -> dict:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    name = (name or "").strip()
    if not name:
        raise ValueError("Channel name is required")
    category = guild.get_channel(category_id) if category_id else None
    if category is not None and not isinstance(category, discord.CategoryChannel):
        category = None
    reason = f"Dashboard by {actor.get('username') if actor else 'unknown'}"
    if kind == "category":
        ch = await guild.create_category(name=name, reason=reason)
    elif kind == "voice":
        ch = await guild.create_voice_channel(name=name, category=category, reason=reason)
    else:
        ch = await guild.create_text_channel(name=name, category=category, topic=topic or None, reason=reason)
    audit.log("create_channel", actor, {"channel_id": str(ch.id), "name": name, "kind": kind})
    return {"ok": True, "channel_id": str(ch.id), "name": name}


async def edit_channel(bot, *, channel_id: int, name: str | None = None, topic: str | None = None, actor=None) -> dict:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    ch = guild.get_channel(channel_id)
    if ch is None:
        ch = await bot.fetch_channel(channel_id)
    kwargs: dict[str, Any] = {}
    if name is not None and name.strip():
        kwargs["name"] = name.strip()
    if topic is not None and hasattr(ch, "edit"):
        kwargs["topic"] = topic
    if not kwargs:
        raise ValueError("No changes provided")
    kwargs["reason"] = f"Dashboard by {actor.get('username') if actor else 'unknown'}"
    await ch.edit(**kwargs)
    audit.log("edit_channel", actor, {"channel_id": str(channel_id), "changes": list(kwargs.keys())})
    return {"ok": True, "channel_id": str(channel_id)}


async def delete_channel(bot, *, channel_id: int, actor=None) -> dict:
    guild = get_guild(bot)
    if guild is None:
        raise ValueError("Guild not available")
    ch = guild.get_channel(channel_id)
    if ch is None:
        ch = await bot.fetch_channel(channel_id)
    name = getattr(ch, "name", str(channel_id))
    await ch.delete(reason=f"Dashboard by {actor.get('username') if actor else 'unknown'}")
    audit.log("delete_channel", actor, {"channel_id": str(channel_id), "name": name})
    return {"ok": True, "channel_id": str(channel_id), "name": name}


def bot_status(bot) -> dict[str, Any]:
    return {
        "user": str(bot.user) if bot.user else None,
        "user_id": str(bot.user.id) if bot.user else None,
        "latency_ms": round(bot.latency * 1000, 1),
        "guilds": len(bot.guilds),
        "extensions": sorted(bot.extensions.keys()),
        "cogs": sorted(bot.cogs.keys()),
        "is_ready": bot.is_ready(),
    }


def run_git_pull(repo_dir: str) -> dict[str, Any]:
    """Run git pull in repo dir. Returns output. No secrets."""
    try:
        r = subprocess.run(
            ["git", "pull", "--ff-only"],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return {"ok": r.returncode == 0, "code": r.returncode, "stdout": r.stdout[-4000:], "stderr": r.stderr[-2000:]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def schedule_restart():
    """Schedule a systemd restart of the bot service after response is sent."""
    def _do():
        try:
            subprocess.Popen(["sudo", "systemctl", "restart", "bot-cr.service"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    # give the HTTP response time to flush
    import threading
    threading.Timer(1.0, _do).start()


async def enable_all_cogs(bot, actor=None) -> dict:
    from dashboard.manage import list_cogs
    # reuse local list
    modules_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "modules")
    available = []
    try:
        for name in sorted(os.listdir(modules_dir)):
            path = os.path.join(modules_dir, name)
            if not os.path.isdir(path) or name.startswith("_"):
                continue
            if os.path.exists(os.path.join(path, "__init__.py")) or os.path.exists(os.path.join(path, "cog.py")):
                available.append(f"modules.{name}")
    except Exception:
        pass
    cogs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "cogs")
    try:
        for name in sorted(os.listdir(cogs_dir)):
            if name.endswith('.py') and not name.startswith('_'):
                available.append(f"cogs.{name[:-3]}")
    except Exception:
        pass
    loaded_now = []
    errors = []
    for ext in sorted(set(available)):
        if ext in bot.extensions:
            continue
        try:
            await bot.load_extension(ext)
            loaded_now.append(ext)
        except Exception as exc:
            errors.append(f"{ext}: {exc}")
    audit.log("enable_all_cogs", actor, {"loaded": loaded_now, "errors": errors[:5]})
    return {"ok": True, "loaded": loaded_now, "errors": errors}


def check_for_update(repo_dir: str) -> dict[str, Any]:
    """Fetch and compare local HEAD to upstream without pulling."""
    try:
        subprocess.run(["git", "fetch", "--quiet"], cwd=repo_dir, capture_output=True, text=True, timeout=60)
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
        branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
        upstream = subprocess.run(["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
        up = (upstream.stdout or "").strip()
        local = (head.stdout or "").strip()
        br = (branch.stdout or "").strip()
        behind = ahead = 0
        remote_head = ""
        if up:
            counts = subprocess.run(["git", "rev-list", "--left-right", "--count", f"HEAD...{up}"], cwd=repo_dir, capture_output=True, text=True, timeout=10)
            parts = (counts.stdout or "0\t0").strip().split()
            if len(parts) >= 2:
                ahead, behind = int(parts[0]), int(parts[1])
            rh = subprocess.run(["git", "rev-parse", "--short", up], cwd=repo_dir, capture_output=True, text=True, timeout=10)
            remote_head = (rh.stdout or "").strip()
        return {"ok": True, "branch": br, "local": local, "upstream": up, "remote": remote_head, "behind": behind, "ahead": ahead, "update_available": behind > 0}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


COMMAND_PERMS_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "dashboard_command_perms.json")


def _load_command_perms() -> dict:
    try:
        import json
        with open(COMMAND_PERMS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"commands": {}}


def _save_command_perms(data: dict) -> None:
    import json
    os.makedirs(os.path.dirname(COMMAND_PERMS_PATH), exist_ok=True)
    tmp = COMMAND_PERMS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, COMMAND_PERMS_PATH)


def get_command_perm(name: str) -> dict:
    data = _load_command_perms()
    return (data.get("commands") or {}).get(name) or {"allowed_roles": [], "allowed_users": [], "disabled": False}


def set_command_perm(name: str, *, allowed_roles: list[str] | None = None, allowed_users: list[str] | None = None, disabled: bool | None = None, actor=None) -> dict:
    data = _load_command_perms()
    cmds = data.setdefault("commands", {})
    cur = cmds.get(name) or {"allowed_roles": [], "allowed_users": [], "disabled": False}
    if allowed_roles is not None:
        cur["allowed_roles"] = [str(x) for x in allowed_roles if str(x).strip()]
    if allowed_users is not None:
        cur["allowed_users"] = [str(x) for x in allowed_users if str(x).strip()]
    if disabled is not None:
        cur["disabled"] = bool(disabled)
    cmds[name] = cur
    _save_command_perms(data)
    audit.log("set_command_perm", actor, {"command": name, "config": cur})
    return cur


async def run_command(bot, *, channel, member, content: str) -> dict:
    """Run a prefix command through the bot, replying in ``channel``.

    The command executes with the bot's identity/HTTP session, while checks and
    converters see ``member`` (the dashboard user) as the author.
    """
    import datetime
    import types

    from discord.ext import commands as dcommands

    content = (content or "").strip()
    if not content:
        raise ValueError("Command is empty")
    if not content.startswith(config.PREFIX):
        content = config.PREFIX + content

    async def _reply(text=None, **kwargs):
        if text is not None:
            return await channel.send(str(text))

    async def _delete():
        return None

    async def _noop(*args, **kwargs):
        return None

    message = types.SimpleNamespace(
        _state=bot._connection,
        id=0,
        content=content,
        channel=channel,
        guild=getattr(channel, "guild", None),
        author=member,
        created_at=datetime.datetime.now(datetime.timezone.utc),
        edited_at=None,
        attachments=[],
        mentions=[],
        mention_roles=[],
        role_mentions=[],
        reference=None,
        tts=False,
        pinned=False,
        type=discord.MessageType.default,
        flags=None,
        stickers=[],
        embeds=[],
        components=[],
        webhook_id=None,
        application=None,
        jump_url="",
        reply=_reply,
        delete=_delete,
        edit=_noop,
        add_reaction=_noop,
    )

    ctx = await bot.get_context(message)
    if ctx.command is None:
        raise ValueError(f"Unknown prefix command: {content.split()[0]}")

    captured: list[str] = []

    def _capture(text) -> None:
        if text is not None and str(text).strip():
            captured.append(str(text))

    original_send = ctx.send
    original_reply = ctx.reply

    async def send(*args, **kwargs):
        _capture(args[0] if args else kwargs.get("content"))
        return await original_send(*args, **kwargs)

    async def reply(*args, **kwargs):
        _capture(args[0] if args else kwargs.get("content"))
        return await original_reply(*args, **kwargs)

    ctx.send = send
    ctx.reply = reply
    try:
        await bot.invoke(ctx)
    except dcommands.CommandError as exc:
        raise ValueError(str(exc)) from exc
    return {"command": ctx.command.qualified_name, "output": "\n".join(captured)}
