"""Task management slash command group with Casablanca timezone awareness."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands

from core.perms import Capability, has_capability

LOG = logging.getLogger("bot.task.commands")
CASA_TZ = ZoneInfo("Africa/Casablanca")


def format_casa_dt(dt_iso: str | None) -> str:
    """Format UTC ISO datetime into human-readable Casablanca timezone string."""
    if not dt_iso:
        return "None"
    try:
        dt = datetime.fromisoformat(dt_iso)
        return dt.astimezone(CASA_TZ).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return dt_iso[:19].replace("T", " ")


class TaskCommands(commands.Cog):
    """Club task management grouped under the /task prefix."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_group(name="task", description="Club task and assignment management.")
    async def task(self, ctx: commands.Context) -> None:
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/task list`, `/task create`, `/task mine`, `/task block`, or `/task complete`.", ephemeral=True)

    @task.command(name="list", description="List active club tasks.")
    async def list_tasks(
        self,
        ctx: commands.Context,
        status: Literal["todo", "in_progress", "review", "completed", "blocked", "cancelled"] | None = None,
        assignee: discord.Member | None = None,
    ) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tasks_repo", None)
        if not repo:
            await ctx.send("Task service unavailable.", ephemeral=True)
            return

        assignee_id = assignee.id if assignee else None
        rows = await repo.list_tasks(status=status, assignee_user_id=assignee_id, limit=20)
        if not rows:
            await ctx.send("No matching tasks found.", ephemeral=True)
            return

        lines = []
        for t in rows:
            prio = t.get("priority", "medium").upper()
            st = t.get("status", "todo")
            assign = f"<@{t.get('assignee_user_id')}>" if t.get("assignee_user_id") else "Unassigned"
            due = format_casa_dt(t.get("due_at"))
            lines.append(f"`{t.get('task_id')}` **{t.get('title')}** [{prio} | {st}] - {assign} (Due: {due})")

        embed = discord.Embed(title="Club Tasks", description="\n".join(lines), color=0x00A2FF)
        await ctx.send(embed=embed)

    @task.command(name="mine", description="View all tasks assigned to you.")
    async def my_tasks(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)
        repo = getattr(self.bot, "tasks_repo", None)
        rows = await repo.list_tasks(assignee_user_id=ctx.author.id, limit=25) if repo else []
        if not rows:
            await ctx.send("You have no tasks assigned.", ephemeral=True)
            return

        lines = [f"`{t.get('task_id')}` **{t.get('title')}** [{t.get('status')}] (Due: {format_casa_dt(t.get('due_at'))})" for t in rows]
        embed = discord.Embed(title="My Assigned Tasks", description="\n".join(lines), color=0x2ECC71)
        await ctx.send(embed=embed, ephemeral=True)

    @task.command(name="view", description="View detailed information about a specific task.")
    async def view_task(self, ctx: commands.Context, task_id: str) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tasks_repo", None)
        task = await repo.get_task(task_id) if repo else None
        if not task:
            await ctx.send(f"Task `{task_id}` not found.", ephemeral=True)
            return

        embed = discord.Embed(title=f"Task: {task.get('title')}", description=task.get("description") or "No description", color=0x00A2FF)
        embed.add_field(name="Task ID", value=f"`{task.get('task_id')}`", inline=True)
        embed.add_field(name="Status", value=str(task.get("status")).upper(), inline=True)
        embed.add_field(name="Priority", value=str(task.get("priority")).upper(), inline=True)
        embed.add_field(name="Assignee", value=f"<@{task.get('assignee_user_id')}>" if task.get("assignee_user_id") else "Unassigned", inline=True)
        embed.add_field(name="Due (Casablanca)", value=format_casa_dt(task.get("due_at")), inline=True)
        embed.add_field(name="Created", value=format_casa_dt(task.get("created_at")), inline=True)
        await ctx.send(embed=embed)

    @task.command(name="create", description="Create a new tracked task.")
    async def create_task(
        self,
        ctx: commands.Context,
        title: str,
        priority: Literal["low", "medium", "high", "urgent"] = "medium",
        assignee: discord.Member | None = None,
        due_date_iso: str | None = None,
        description: str = "",
    ) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tasks_repo", None)
        if not repo:
            return

        created = await repo.create_task(
            title=title,
            creator_user_id=ctx.author.id,
            description=description,
            assignee_user_id=assignee.id if assignee else None,
            priority=priority,
            due_at_iso=due_date_iso,
        )
        await ctx.send(f"Created task **{title}** (`{created.get('task_id')}`).")

    @task.command(name="block", description="Mark a task as blocked with an explanation.")
    async def block_task(self, ctx: commands.Context, task_id: str, reason: str) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tasks_repo", None)
        if not repo:
            return
        await repo.block_task(task_id, reason)
        await ctx.send(f"Task `{task_id}` marked as **blocked**. Reason: {reason}")

    @task.command(name="complete", description="Mark a task as completed.")
    async def complete_task(self, ctx: commands.Context, task_id: str, resolution: str = "") -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tasks_repo", None)
        if not repo:
            return
        await repo.complete_task(task_id, resolution)
        await ctx.send(f"Task `{task_id}` marked as **completed**.")

    @task.command(name="overdue", description="List all past-due tasks.")
    async def overdue_tasks(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=False)
        repo = getattr(self.bot, "tasks_repo", None)
        rows = await repo.list_overdue_tasks() if repo else []
        if not rows:
            await ctx.send("No overdue tasks found! Great work.", ephemeral=True)
            return

        lines = [f"`{t.get('task_id')}` **{t.get('title')}** (Due: {format_casa_dt(t.get('due_at'))}) - <@{t.get('assignee_user_id')}>" for t in rows]
        embed = discord.Embed(title="Overdue Tasks (Casablanca Time)", description="\n".join(lines), color=0xE74C3C)
        await ctx.send(embed=embed)

    @task.command(name="delete", description="Delete a task (creator or manager only).")
    async def delete_task(self, ctx: commands.Context, task_id: str) -> None:
        await ctx.defer(ephemeral=True)
        repo = getattr(self.bot, "tasks_repo", None)
        if not repo:
            return

        task = await repo.get_task(task_id)
        if not task:
            await ctx.send("Task not found.", ephemeral=True)
            return

        is_owner = str(task.get("creator_user_id")) == str(ctx.author.id)
        is_manager = has_capability(ctx.author, Capability.CELL_LEADER)
        if not (is_owner or is_manager):
            await ctx.send("Permission denied. Only the task creator or a Cell Leader may delete this task.", ephemeral=True)
            return

        await repo.delete_task(task_id)
        await ctx.send(f"Task `{task_id}` deleted successfully.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(TaskCommands(bot))
