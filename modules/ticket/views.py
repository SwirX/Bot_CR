"""Interactive UI views for ticket actions."""

from __future__ import annotations

import logging
import discord
from core.perms import Capability, has_capability

LOG = logging.getLogger("bot.ticket.views")


class TicketControlView(discord.ui.View):
    """Staff control buttons for managing active tickets."""

    def __init__(self, bot: discord.Client, ticket_id: str) -> None:
        super().__init__(timeout=None)
        self.bot = bot
        self.ticket_id = ticket_id

    @discord.ui.button(label="Claim Ticket", style=discord.ButtonStyle.primary, custom_id="ticket_btn_claim")
    async def claim_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not has_capability(interaction.user, Capability.IT_MEMBER):
            await interaction.response.send_message("Only staff or IT members can claim tickets.", ephemeral=True)
            return

        repo = getattr(self.bot, "tickets_repo", None)
        if repo:
            await repo.update_status(self.ticket_id, "claimed")

        button.disabled = True
        button.label = f"Claimed by {interaction.user.display_name}"
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(f"Ticket `{self.ticket_id}` claimed by {interaction.user.mention}.")

    @discord.ui.button(label="Close Ticket", style=discord.ButtonStyle.danger, custom_id="ticket_btn_close")
    async def close_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not has_capability(interaction.user, Capability.IT_MEMBER):
            await interaction.response.send_message("Only staff can close tickets.", ephemeral=True)
            return

        repo = getattr(self.bot, "tickets_repo", None)
        if repo:
            await repo.update_status(self.ticket_id, "closed")

        for child in self.children:
            if isinstance(child, discord.ui.Button):
                child.disabled = True

        await interaction.response.edit_message(view=self)
        await interaction.followup.send(f"Ticket `{self.ticket_id}` has been closed by {interaction.user.mention}.")
