"""Interactive entertainment and utility commands grouped under /fun."""

from __future__ import annotations

import random
from typing import Literal

import discord
from discord.ext import commands

EIGHT_BALL_ANSWERS = [
    "It is certain.",
    "Without a doubt.",
    "You may rely on it.",
    "Ask again later.",
    "Better not tell you now.",
    "Cannot predict now.",
    "Don't count on it.",
    "My reply is no.",
    "Very doubtful.",
]


class FunCommands(commands.Cog):
    """Entertainment and community mini-games grouped under /fun."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="fun", description="Community mini-games and entertainment.")
    async def fun(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/fun coinflip`, `/fun dice`, `/fun 8ball`, or `/fun choose`.", ephemeral=True)

    @fun.command(name="coinflip", description="Flip a coin.")
    async def coinflip(self, ctx: commands.Context) -> None:
        result = random.choice(["Heads", "Tails"])
        await ctx.send(f"Result: **{result}**")

    @fun.command(name="dice", description="Roll a die.")
    async def dice(self, ctx: commands.Context, sides: int = 6) -> None:
        sides = max(2, min(sides, 100))
        result = random.randint(1, sides)
        await ctx.send(f"Rolled a d{sides}: **{result}**")

    @fun.command(name="8ball", description="Ask the magic 8-ball a question.")
    async def eight_ball(self, ctx: commands.Context, question: str) -> None:
        answer = random.choice(EIGHT_BALL_ANSWERS)
        await ctx.send(f"Question: *{question}*\nAnswer: **{answer}**")

    @fun.command(name="choose", description="Pick one item from comma-separated options.")
    async def choose(self, ctx: commands.Context, options: str) -> None:
        choices = [c.strip() for c in options.split(",") if c.strip()]
        if len(choices) < 2:
            await ctx.send("Please provide at least two comma-separated choices.", ephemeral=True)
            return
        pick = random.choice(choices)
        await ctx.send(f"Choice: **{pick}**")


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(FunCommands(bot))
