"""Discord UI Modals and Views for member verification."""

from __future__ import annotations

import logging
import discord
from discord import ui

from cogs._gender import normalize_gender
from modules.verification.service import apply_verified_roles, build_cursive_nickname

LOG = logging.getLogger("bot.verification.views")


class VerificationModal(ui.Modal, title="Club Verification: Real Name"):
    full_name = ui.TextInput(
        label="Real full name (Official ID)",
        placeholder="e.g. Yassine El Amrani",
        min_length=3,
        max_length=64,
        required=True,
    )
    gender = ui.TextInput(
        label="Gender / Genre",
        placeholder="Male / Female or Homme / Femme",
        min_length=3,
        max_length=16,
        required=True,
    )
    birthday = ui.TextInput(
        label="Birthdate (optional, YYYY-MM-DD)",
        placeholder="2005-08-20",
        min_length=8,
        max_length=10,
        required=False,
    )

    def __init__(self, bot: discord.Client) -> None:
        super().__init__()
        self.bot = bot

    async def on_submit(self, interaction: discord.Interaction) -> None:
        name = self.full_name.value.strip()
        gender_raw = normalize_gender(self.gender.value)
        if gender_raw is None:
            await interaction.response.send_message(
                "Invalid gender. Please re-open the form and enter Male/Female or Homme/Femme.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        member = interaction.user
        if not isinstance(member, discord.Member):
            guild = interaction.guild
            member = guild.get_member(interaction.user.id) if guild else None

        if not member:
            await interaction.followup.send("Could not locate your server membership. Please ask staff.", ephemeral=True)
            return

        cursive_nick = build_cursive_nickname(name)

        # 1. Update nickname
        try:
            await member.edit(nick=cursive_nick, reason="Verification: cursive nickname applied")
        except discord.Forbidden:
            LOG.warning("Missing permissions to set nickname for %s", member.id)
        except Exception as exc:
            LOG.warning("Error setting nickname for %s: %s", member.id, exc)

        # 2. Persist in database
        users_repo = getattr(self.bot, "users_repo", None)
        if users_repo:
            try:
                await users_repo.upsert_user(
                    user_id=member.id,
                    username=member.name,
                    display_name=cursive_nick,
                    avatar_url=str(member.display_avatar.url) if member.display_avatar else None,
                )
                await users_repo.mark_verified(
                    user_id=member.id,
                    real_name=name,
                    cursive_nickname=cursive_nick,
                    gender=gender_raw,
                    birthday_date=self.birthday.value.strip() or None,
                )
            except Exception as exc:
                LOG.error("Failed to persist verification for %s: %s", member.id, exc)

        # 3. Assign verified and new member roles
        try:
            await apply_verified_roles(member, gender_raw)
        except Exception as exc:
            LOG.error("Failed to assign roles for %s: %s", member.id, exc)

        await interaction.followup.send(
            f"Verification complete. Welcome to the club! Your nickname is now **{cursive_nick}**.",
            ephemeral=True,
        )


class StartVerificationView(ui.View):
    """Persistent interactive view presenting the verification trigger button."""

    def __init__(self, bot: discord.Client) -> None:
        super().__init__(timeout=None)
        self.bot = bot

    @ui.button(
        label="Verify with Real Name",
        style=discord.ButtonStyle.success,
        custom_id="cr_bot:verify_start_btn",
    )
    async def start_verification(self, interaction: discord.Interaction, _button: ui.Button) -> None:
        await interaction.response.send_modal(VerificationModal(self.bot))
