"""Member profile, activity stats, leaderboard, and club-os linking commands."""

from __future__ import annotations

import logging
from typing import Literal

import discord
from discord.ext import commands

from data.levels import progress_towards_next_level
from modules.verification.service import build_cursive_nickname

LOG = logging.getLogger("bot.member.commands")


class MemberCommands(commands.Cog):
    """Commands for viewing and managing member profiles, XP, and accounts."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="member", description="Member profile and engagement tools.")
    async def member(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/member profile`, `/member leaderboard`, or `/member link`.", ephemeral=True)

    @member.command(name="profile", description="View club profile, activity level, and stats.")
    async def profile(self, ctx: commands.Context, user: discord.Member | None = None) -> None:
        await ctx.defer(ephemeral=False)
        target = user or ctx.author
        if not isinstance(target, discord.Member):
            await ctx.send("Target member not found.", ephemeral=True)
            return

        users_repo = getattr(self.bot, "users_repo", None)
        stats_repo = getattr(self.bot, "stats_repo", None)

        verif = await users_repo.get_verification(target.id) if users_repo else {}
        stats = await stats_repo.get_stats(target.id) if stats_repo else {}
        settings_repo = getattr(self.bot, "settings_repo", None)
        linked_club_id = await settings_repo.get_setting(f"link:discord:{target.id}") if settings_repo else None

        xp = int((stats or {}).get("xp", 0))
        level = int((stats or {}).get("level", 0))
        messages = int((stats or {}).get("messages_count", 0))
        voice_seconds = int((stats or {}).get("voice_seconds", 0))
        voice_hours = round(voice_seconds / 3600.0, 1)

        real_name = (verif or {}).get("real_name", "Unverified")
        cursive_nick = (verif or {}).get("cursive_nickname", target.display_name)
        verified = bool((verif or {}).get("is_verified", False))

        progress_curr, progress_req = progress_towards_next_level(xp)
        percent = int((progress_curr / max(1, progress_req)) * 100)

        embed = discord.Embed(
            title=f"Club Profile: {cursive_nick}",
            color=0x00FF88 if verified else 0xFFAA00,
        )
        if target.display_avatar:
            embed.set_thumbnail(url=target.display_avatar.url)

        embed.add_field(name="Real Name", value=real_name, inline=True)
        embed.add_field(name="Verification", value="Verified Member" if verified else "Pending Verification", inline=True)
        if linked_club_id:
            embed.add_field(name="Club OS Linked", value=f"`{linked_club_id}`", inline=True)
        embed.add_field(name="Activity Level", value=f"Level {level} ({xp:,} XP)", inline=True)
        embed.add_field(name="Progress", value=f"{progress_curr}/{progress_req} XP ({percent}%)", inline=True)
        embed.add_field(name="Messages", value=f"{messages:,}", inline=True)
        embed.add_field(name="Voice Hours", value=f"{voice_hours}h", inline=True)

        await ctx.send(embed=embed)

    @member.command(name="leaderboard", description="View guild rankings by XP, message count, or voice activity.")
    async def leaderboard(self, ctx: commands.Context, metric: Literal["xp", "messages", "voice"] = "xp") -> None:
        await ctx.defer(ephemeral=False)
        stats_repo = getattr(self.bot, "stats_repo", None)
        if not stats_repo:
            await ctx.send("Stats service unavailable.", ephemeral=True)
            return

        top_rows = await stats_repo.get_leaderboard(metric=metric, limit=10)
        if not top_rows:
            await ctx.send("No recorded activity on the leaderboard yet.", ephemeral=True)
            return

        lines = []
        for rank, row in enumerate(top_rows, 1):
            uid = int(row.get("user_id", 0))
            user_label = f"<@{uid}>"
            if metric == "xp":
                val = f"Level {row.get('level', 0)} ({int(row.get('xp', 0)):,} XP)"
            elif metric == "voice":
                hours = round(int(row.get("voice_seconds", 0)) / 3600.0, 1)
                val = f"{hours}h in voice"
            else:
                val = f"{int(row.get('messages_count', 0)):,} messages"
            lines.append(f"**#{rank}** {user_label} - {val}")

        embed = discord.Embed(
            title=f"Guild Leaderboard: {metric.upper()}",
            description="\n".join(lines),
            color=0x00A2FF,
        )
        await ctx.send(embed=embed)

    @member.command(name="link", description="Link your Discord identity to your official club-os member profile.")
    async def link_club_os(self, ctx: commands.Context, member_id: str) -> None:
        await ctx.defer(ephemeral=True)
        reader = getattr(self.bot, "club_os_repo", None)
        settings_repo = getattr(self.bot, "settings_repo", None)
        audit_repo = getattr(self.bot, "audit_repo", None)
        if not reader or not settings_repo:
            await ctx.send("Club OS integration service unavailable.", ephemeral=True)
            return

        clean_id = member_id.strip()
        club_member = await reader.get_member(clean_id)
        if not club_member:
            await ctx.send(f"Could not locate active member with ID `{clean_id}` in club-os.", ephemeral=True)
            return

        disp = club_member.get("display_name", "Unknown")
        await settings_repo.set_setting(
            f"link:discord:{ctx.author.id}",
            clean_id,
            description=f"Club OS link for user {ctx.author.id} ({disp})",
        )

        if audit_repo:
            await audit_repo.log_event(
                actor_id=ctx.author.id,
                action="member_link_club_os",
                target=ctx.author.id,
                metadata={"club_os_member_id": clean_id, "display_name": disp},
            )

        await ctx.send(
            f"Successfully linked to club-os profile: **{disp}** (`{clean_id}`) [Lifecycle: {club_member.get('lifecycle', 'active')}].",
            ephemeral=True,
        )

    @member.command(name="unlink", description="Remove link to club-os member profile.")
    async def unlink_club_os(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)
        settings_repo = getattr(self.bot, "settings_repo", None)
        audit_repo = getattr(self.bot, "audit_repo", None)
        if not settings_repo:
            await ctx.send("Settings service unavailable.", ephemeral=True)
            return

        existing = await settings_repo.get_setting(f"link:discord:{ctx.author.id}")
        if not existing:
            await ctx.send("No linked club-os account found.", ephemeral=True)
            return

        db = getattr(self.bot, "db", None)
        if db:
            await db.delete_row("system_settings", f"link:discord:{ctx.author.id}")

        if audit_repo:
            await audit_repo.log_event(
                actor_id=ctx.author.id,
                action="member_unlink_club_os",
                target=ctx.author.id,
                metadata={"previously_linked": existing},
            )

        await ctx.send("Successfully unlinked your club-os profile.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MemberCommands(bot))
