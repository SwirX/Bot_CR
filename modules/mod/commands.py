"""Consolidated moderation command group for warnings, purges, and timeouts."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Literal

import discord
from discord import app_commands
from discord.ext import commands

import config
from cogs._perms import is_cell_chief
from core.perms import is_bot_admin, require_admin
from data.names import decursive
from modules.verification.admin_service import run_set_name

LOG = logging.getLogger("bot.mod.commands")


def can_set_name(member: Any) -> bool:
    """Who may assign a real name by hand: unit heads, ``SETNAME_ROLE_IDS``
    and bot administrators.

    Heads are matched by role *name* rather than ID because four of the six
    hold no channel permissions at all, so a permission-based gate would never
    reach them; ``SETNAME_ROLE_IDS`` exists for roles whose name says nothing
    about rank, starting with Moderator.
    """
    if not isinstance(member, discord.Member) or member.bot:
        return False
    if is_bot_admin(member) or is_cell_chief(member):
        return True
    return bool({role.id for role in member.roles} & config.SETNAME_ROLE_IDS)


def require_set_name():
    """Gate /mod setname on :func:`can_set_name`."""

    async def predicate(ctx: commands.Context) -> bool:
        if can_set_name(ctx.author):
            return True
        raise commands.MissingPermissions(["setname"])

    return commands.check(predicate)


def _mod_group_gate(ctx: commands.Context) -> bool:
    """Reach the /mod group.

    Was ``manage_messages``, which four of the six unit heads do not hold at
    all. The group check only ever fires for ``!mod …`` — an
    ``app_commands.Group`` carries no checks of its own — so slash callers fall
    through to each subcommand's gate instead. Widening it costs nothing: every
    other subcommand now declares its permission rather than leaning on this.
    """
    if ctx.permissions.manage_messages or can_set_name(ctx.author):
        return True
    raise commands.MissingPermissions(["manage_messages"])


class ModerationCommands(commands.Cog):
    """Staff moderation tools grouped under the /mod prefix."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="mod", description="Server moderation tools.")
    @commands.check(_mod_group_gate)
    async def mod(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/mod warn`, `/mod history`, `/mod purge`, `/mod timeout`, etc.", ephemeral=True)

    @mod.command(name="warn", description="Issue a formal warning to a member.")
    @commands.has_permissions(manage_messages=True)
    async def warn(self, ctx: commands.Context, member: discord.Member, reason: str = "Rule violation") -> None:
        await ctx.defer(ephemeral=False)
        mod_repo = getattr(self.bot, "mod_repo", None)
        if mod_repo:
            await mod_repo.log_action(
                target_user_id=member.id,
                moderator_user_id=ctx.author.id,
                action_type="warn",
                reason=reason,
            )

        try:
            await member.send(f"Warning issued in **{ctx.guild.name}**: {reason}")
        except discord.Forbidden:
            pass

        await ctx.send(f"Warning issued to {member.mention}. Reason: {reason}")

    @mod.command(name="history", description="View logged moderation actions for a member.")
    @commands.has_permissions(manage_messages=True)
    async def history(self, ctx: commands.Context, member: discord.Member) -> None:
        await ctx.defer(ephemeral=True)
        mod_repo = getattr(self.bot, "mod_repo", None)
        if not mod_repo:
            await ctx.send("Moderation repository unavailable.", ephemeral=True)
            return

        actions = await mod_repo.get_history(member.id, limit=15)
        if not actions:
            await ctx.send(f"No moderation history recorded for {member.display_name}.", ephemeral=True)
            return

        lines = [f"`[{a.get('created_at', '')[:10]}]` **{a.get('action_type', '').upper()}**: {a.get('reason', '')}" for a in actions]
        embed = discord.Embed(
            title=f"Mod History: {member.display_name}",
            description="\n".join(lines),
            color=0xFF9900,
        )
        await ctx.send(embed=embed, ephemeral=True)

    @mod.command(name="clear", description="Clear active warnings for a member.")
    @require_admin()
    async def clear_warnings(self, ctx: commands.Context, member: discord.Member) -> None:
        await ctx.defer(ephemeral=True)
        mod_repo = getattr(self.bot, "mod_repo", None)
        count = await mod_repo.clear_active_warnings(member.id) if mod_repo else 0
        await ctx.send(f"Cleared {count} active warning(s) for {member.mention}.", ephemeral=True)

    @mod.command(name="purge", description="Bulk delete messages in the current channel.")
    @commands.has_permissions(manage_messages=True)
    async def purge(self, ctx: commands.Context, amount: int = 10, user: discord.Member | None = None) -> None:
        await ctx.defer(ephemeral=True)
        amount = min(max(1, amount), 100)
        channel = ctx.channel
        if not isinstance(channel, discord.TextChannel):
            await ctx.send("Purge must be performed in a text channel.", ephemeral=True)
            return

        def check_msg(msg: discord.Message) -> bool:
            return msg.author.id == user.id if user else True

        deleted = await channel.purge(limit=amount, check=check_msg)
        await ctx.send(f"Deleted {len(deleted)} message(s).", ephemeral=True)

    @mod.command(name="timeout", description="Timeout/mute a member for a specified duration in minutes.")
    @commands.has_permissions(moderate_members=True)
    async def timeout(self, ctx: commands.Context, member: discord.Member, minutes: int = 10, reason: str = "Rule violation") -> None:
        await ctx.defer(ephemeral=False)
        duration = timedelta(minutes=max(1, min(minutes, 40320)))
        await member.timeout(duration, reason=reason)

        mod_repo = getattr(self.bot, "mod_repo", None)
        if mod_repo:
            await mod_repo.log_action(member.id, ctx.author.id, "timeout", f"{minutes}m - {reason}")

        await ctx.send(f"{member.mention} timed out for {minutes} minute(s). Reason: {reason}")

    @mod.command(name="kick", description="Kick a member from the guild.")
    @commands.has_permissions(kick_members=True)
    async def kick(self, ctx: commands.Context, member: discord.Member, reason: str = "Rule violation") -> None:
        await ctx.defer(ephemeral=False)
        await member.kick(reason=reason)

        mod_repo = getattr(self.bot, "mod_repo", None)
        if mod_repo:
            await mod_repo.log_action(member.id, ctx.author.id, "kick", reason)

        audit_repo = getattr(self.bot, "audit_repo", None)
        if audit_repo:
            await audit_repo.log_event(
                actor_id=ctx.author.id,
                action="mod_kick",
                target=member.id,
                result="success",
                metadata={"reason": reason},
            )

        await ctx.send(f"{member.mention} has been kicked. Reason: {reason}")

    @mod.command(name="setname", description="Assign a member's real name and cursive nickname.")
    @app_commands.describe(
        member="The member to rename.",
        name="Their real full name (leave empty to use their current name).",
    )
    @require_set_name()
    async def setname(
        self, ctx: commands.Context, member: discord.Member, *, name: str = ""
    ) -> None:
        """Type a member's real full name by hand when they never ran the form."""
        await ctx.defer(ephemeral=True)
        real_name = name.strip() or decursive(member.display_name).strip()
        ok, message = await run_set_name(
            member, real_name, getattr(self.bot, "users_repo", None)
        )
        if ok:
            audit_repo = getattr(self.bot, "audit_repo", None)
            if audit_repo:
                await audit_repo.log_event(
                    actor_id=ctx.author.id,
                    action="member_set_name",
                    target=member.id,
                    metadata={"real_name": real_name},
                )
        await ctx.send(message, ephemeral=True)

    @mod.command(name="audit", description="View recent moderation and security audit records.")
    @commands.has_permissions(manage_messages=True)
    async def mod_audit(self, ctx: commands.Context, limit: int = 10) -> None:
        await ctx.defer(ephemeral=True)
        audit_repo = getattr(self.bot, "audit_repo", None)
        if not audit_repo:
            await ctx.send("Audit service unavailable.", ephemeral=True)
            return

        events = await audit_repo.list_events(limit=limit)
        if not events:
            await ctx.send("No recent audit records found.", ephemeral=True)
            return

        lines = [
            f"`[{(e.get('created_at') or '')[:19].replace('T', ' ')}]` **{e.get('action_type')}**: <@{e.get('moderator_user_id')}> -> <@{e.get('target_user_id')}>"
            for e in events
        ]
        embed = discord.Embed(title="Moderation Audit Records", description="\n".join(lines), color=0xFF9900)
        await ctx.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ModerationCommands(bot))
