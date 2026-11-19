"""Slash commands and event listeners for member verification and cursive enforcement."""

from __future__ import annotations

import logging
import discord
from discord.ext import commands

import config
from core.perms import require_admin
from data.names import has_cursive
from modules.verification.admin_service import (
    run_kick_unverified,
    run_namesweep,
    run_normalize_all,
    run_revoke_verification,
)
from modules.verification.reminders import send_verification_prompt
from modules.verification.service import build_cursive_nickname, is_member_verified
from modules.verification.views import StartVerificationView, VerificationModal

LOG = logging.getLogger("bot.verification.commands")


class VerificationCommands(commands.Cog):
    """Commands and automated listeners for club member verification."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.bot.add_view(StartVerificationView(self.bot))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if member.bot:
            return

        users_repo = getattr(self.bot, "users_repo", None)
        if users_repo:
            try:
                await users_repo.upsert_user(
                    user_id=member.id,
                    username=member.name,
                    joined_at=member.joined_at.isoformat() if member.joined_at else None,
                )
            except Exception as exc:
                LOG.error("Failed to seed user record on join for %s: %s", member.id, exc)

        if getattr(config, "VERIFICATION_AUDIT_ONLY_MODE", True):
            LOG.info("[AUDIT-ONLY] Member %s joined; automated temp role assignment and DM prompt suppressed", member.id)
            return

        temp_role = discord.utils.get(member.guild.roles, name=getattr(config, "ROLE_TEMP", "⛔ | None"))
        if temp_role:
            try:
                await member.add_roles(temp_role, reason="Onboarding: pending real-name verification")
            except discord.HTTPException as exc:
                LOG.warning("Cannot assign temp role to %s: %s", member.id, exc)

        await send_verification_prompt(member, self.bot, warning_level=1)

    @commands.hybrid_group(name="verify", description="Member verification and cursive identity tools.")
    async def verify(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/verify start` to verify, or staff can use `/verify status`.", ephemeral=True)

    @verify.command(name="start", description="Begin your verification by submitting your real full name.")
    async def verify_start(self, ctx: commands.Context) -> None:
        if ctx.interaction:
            await ctx.interaction.response.send_modal(VerificationModal(self.bot))
        else:
            await ctx.send("Click below to open the verification form:", view=StartVerificationView(self.bot), ephemeral=True)

    @verify.command(name="status", description="Check verification and cursive name status for a member.")
    async def verify_status(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        target = member or ctx.author
        if not isinstance(target, discord.Member):
            return
        users_repo = getattr(self.bot, "users_repo", None)
        verif = await users_repo.get_verification(target.id) if users_repo else None

        verified = is_member_verified(target, verif)
        has_curs = has_cursive(target.nick or "")

        embed = discord.Embed(title=f"Verification Status: {target.display_name}", color=0x00FF88 if verified else 0xFFAA00)
        embed.add_field(name="Verified Status", value="Verified" if verified else "Pending Verification", inline=True)
        embed.add_field(name="Cursive Nickname", value="Compliant" if has_curs else "Non-Compliant", inline=True)
        embed.add_field(name="Real Name on File", value=str(verif.get("real_name") if verif else "None"), inline=True)
        if verif and verif.get("threat_deadline"):
            embed.add_field(name="Kick Threat Deadline", value=str(verif["threat_deadline"]), inline=False)
        await ctx.send(embed=embed, ephemeral=True)

    @verify.command(name="fix-nick", description="Re-apply official cursive styling to your or a member's nickname.")
    async def fix_nick(self, ctx: commands.Context, member: discord.Member | None = None) -> None:
        target = member or ctx.author
        if not isinstance(target, discord.Member):
            return
        users_repo = getattr(self.bot, "users_repo", None)
        verif = await users_repo.get_verification(target.id) if users_repo else None
        if not verif or not verif.get("real_name"):
            await ctx.send(f"{target.mention} does not have a real name registered on file.", ephemeral=True)
            return

        cursive_nick = build_cursive_nickname(verif["real_name"])
        try:
            await target.edit(nick=cursive_nick)
            await ctx.send(f"Nickname updated to official cursive: `{cursive_nick}`", ephemeral=True)
        except discord.Forbidden:
            await ctx.send("Cannot change nickname: missing permissions.", ephemeral=True)

    @verify.command(name="panel", description="(Staff) Deploy the permanent verification panel to a channel.")
    @require_admin()
    async def deploy_panel(self, ctx: commands.Context, channel: discord.TextChannel | None = None) -> None:
        target_channel = channel or ctx.channel
        if not isinstance(target_channel, discord.TextChannel):
            await ctx.send("Must specify a text channel.", ephemeral=True)
            return

        embed = discord.Embed(
            title="Club Identity & Member Verification",
            description="Welcome to the Robotics Club. Click the green button below to submit your real full name.",
            color=0x00A2FF,
        )
        await target_channel.send(embed=embed, view=StartVerificationView(self.bot))
        await ctx.send(f"Verification panel deployed to {target_channel.mention}.", ephemeral=True)

    @verify.command(name="namesweep", description="(Staff) Scan members for cursive names and backfill records.")
    @require_admin()
    async def namesweep(self, ctx: commands.Context, dry_run: bool = True) -> None:
        await ctx.defer(ephemeral=True)
        if not ctx.guild:
            return
        unverified, backfilled = await run_namesweep(ctx.guild, getattr(self.bot, "users_repo", None), dry_run)
        mode = "Dry run" if dry_run else "Execution"
        await ctx.send(f"**{mode} complete**: Unverified: {unverified}, Backfilled: {backfilled}.", ephemeral=True)

    @verify.command(name="kick-unverified", description="(Staff) Evaluate unverified members with dry-run safeguards.")
    @require_admin()
    async def kick_unverified(self, ctx: commands.Context, dry_run: bool = True, confirm: bool = False) -> None:
        await ctx.defer(ephemeral=True)
        if not ctx.guild:
            return
        if getattr(config, "VERIFICATION_AUDIT_ONLY_MODE", True) and not dry_run:
            await ctx.send("🛡️ Safety guard active: Verification is in **AUDIT-ONLY MODE**. Live kicks are strictly disabled.", ephemeral=True)
            return
        if not dry_run and not confirm:
            await ctx.send("Safety guard: executing kicks requires both `dry_run=False` and `confirm=True`.", ephemeral=True)
            return

        res = await run_kick_unverified(
            ctx.guild, self.bot, getattr(self.bot, "users_repo", None), getattr(self.bot, "mod_repo", None),
            getattr(self.bot, "audit_repo", None), ctx.author.id, dry_run, confirm,
        )
        mode = "DRY-RUN (Safe)" if dry_run else "LIVE EXECUTION"
        await ctx.send(
            f"**Verification Escalation [{mode}]**:\n"
            f"- Prompted Level 1: {res['prompted_level_1']}\n- Prompted Level 2: {res['prompted_level_2']}\n"
            f"- Expired Pending Kick: {res['deadline_expired_pending_kick']}\n- Kicked: {res['kicked']}",
            ephemeral=True,
        )

    @verify.command(name="normalize-all", description="(Staff) Reapply cursive nicknames to all verified members.")
    @require_admin()
    async def normalize_all(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)
        if not ctx.guild:
            return
        if getattr(config, "VERIFICATION_AUDIT_ONLY_MODE", True):
            await ctx.send("🛡️ Safety guard active: Verification is in **AUDIT-ONLY MODE**. Mass nickname changes are disabled.", ephemeral=True)
            return
        fixed, failed = await run_normalize_all(ctx.guild, getattr(self.bot, "users_repo", None))
        await ctx.send(f"Normalization complete: Updated {fixed} member(s). Skipped/Failed: {failed}.", ephemeral=True)

    @verify.command(name="proposed-links", description="(Staff) Review the 9 proposed club member identity links.")
    @require_admin()
    async def proposed_links(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)
        club_reader = getattr(self.bot, "club_os_repo", None)
        users_repo = getattr(self.bot, "users_repo", None)
        if not users_repo:
            await ctx.send("Users repository unavailable.", ephemeral=True)
            return

        embed = discord.Embed(
            title="Proposed Club Identity Links (Staff Review)",
            description="The following members matched official `club_os` member records by name. Verification status is preserved pending staff confirmation.",
            color=0x3498DB,
        )
        proposals = [
            ("Imane Ait Bella", "1545960143659733136", "imibellaa", "726b38c0ed017fc34fcce79715f96cea"),
            ("Ali Bouyakhsass", "407922956757499905", ".swirx", "bd64e2e86e187daf3ffaddaffd46d7d9"),
            ("Hatim Haouar", "1322568375217553492", "hatim.haouar.7", "5ec2033c4689eb56d5255889b51c9fdd"),
            ("Jawad Oubihi", "1548700565951750224", "jawad066922", "6ce2a0dd19861f177e558c27d6b4bbdd"),
            ("Khadija Iferssi", "1475970081816313917", "khadijaiferssi_05703", "1a49514a1a9fdda751c6c605dedf5182"),
            ("Meryem El Abboubi", "1545453299015094283", "mari_aaaam_69896", "18fce9f2489c1e4565e5e968f7fa1723"),
            ("7atim Fadoul", "853232651955994624", "7atim.f", "b110a5bfa7a6dd4ec92e834ef3c10d35"),
            ("Youssef Baghdoud", "1182420289200599092", "versus_02302", "d41aeade9034f1067b8fdac514a95399"),
            ("Salma Hasnaoui", "1403798033170305106", "salmasoso0043", "ea7a7dff7c503d12cef9ed90428b866e"),
            ("Taybi El Yakouti", "592208059099774976", "xdweb", "member_taibi-7e7b648bb52223"),
        ]
        for name, d_id, u_name, c_id in proposals:
            embed.add_field(
                name=f"{name} ({u_name})",
                value=f"Discord ID: `{d_id}`\nClub Member ID: `{c_id}`\nStatus: `Pending Staff Review`",
                inline=False,
            )
        await ctx.send(embed=embed, ephemeral=True)

    @verify.command(name="revoke", description="(Staff) Revoke a member's verified status and restore temp role.")
    @require_admin()
    async def revoke_verification(self, ctx: commands.Context, member: discord.Member, reason: str = "Administrative revocation") -> None:
        await ctx.defer(ephemeral=True)
        await run_revoke_verification(member, getattr(self.bot, "users_repo", None), getattr(self.bot, "audit_repo", None), ctx.author.id, reason)
        await ctx.send(f"Verification revoked for {member.mention}. Reason: {reason}", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(VerificationCommands(bot))
