"""Bot_CR configuration.

Every knob lives in the environment (loaded from a `.env` file next to this
module). Channel/role names that were previously hard-coded all over the cogs
now come from here, so the bot can be reconfigured without touching code.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


def _env(name: str, default=None, required: bool = False, cast=str):
    """Read an env var, cast it, and enforce required-ness."""
    raw = os.getenv(name)
    if raw is None or raw == "":
        if required:
            raise RuntimeError(f"Missing required environment variable: {name}")
        return default
    try:
        return cast(raw)
    except (TypeError, ValueError):
        return default


# ── Discord ────────────────────────────────────────────────────────────
BOT_TOKEN = _env("BOT_TOKEN", required=True)
PREFIX = _env("PREFIX", "!")

# Enables instant slash-command sync to one server (great for testing).
# Leave empty to sync commands globally (can take up to an hour to propagate).
GUILD_ID = _env("GUILD_ID", default=None, cast=int)

# ── Appwrite data store ────────────────────────────────────────────────
APPWRITE_ENDPOINT = _env("APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1")
APPWRITE_PROJECT_ID = _env("APPWRITE_PROJECT_ID", "club-os-prod", required=True)
APPWRITE_AUTH_TYPE = _env("APPWRITE_AUTH_TYPE", "service_identity")
APPWRITE_API_KEY = _env("APPWRITE_API_KEY", default="")
APPWRITE_SERVICE_EMAIL = _env("APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal")
APPWRITE_SERVICE_PASSWORD = _env("APPWRITE_SERVICE_PASSWORD", "")
APPWRITE_SERVICE_SESSION_TOKEN = _env("APPWRITE_SERVICE_SESSION_TOKEN", "")
APPWRITE_GET_MEMBER_FUNCTION_ID = _env("APPWRITE_GET_MEMBER_FUNCTION_ID", "fn_get_member")
APPWRITE_DATABASE_ID = _env("APPWRITE_DATABASE_ID", "discord_bot")
CLUB_OS_DATABASE_ID = _env("CLUB_OS_DATABASE_ID", "club_os")

# ── Channel names (matches #channel names on the server) ───────────────
VERIFICATION_AUDIT_ONLY_MODE = _env("VERIFICATION_AUDIT_ONLY_MODE", "true").lower() in ("true", "1", "yes")

CHANNEL_RULES = _env("CHANNEL_RULES", "•📚•-rules-of-the-server")
CHANNEL_WELCOME = _env("CHANNEL_WELCOME", "•👋•-joins")
CHANNEL_GOODBYE = _env("CHANNEL_GOODBYE", "•👋•-leaves")
CHANNEL_VERIFICATION = _env("CHANNEL_VERIFICATION", "•📑•-verification")
CHANNEL_ANNOUNCEMENTS = _env("CHANNEL_ANNOUNCEMENTS", "⦿announcements⦿")
CHANNEL_DASHBOARD = _env("CHANNEL_DASHBOARD", "⦿dashboard⦿")
CHANNEL_BOTLOG = _env("CHANNEL_BOTLOG", "🤖bot-development")
CHANNEL_MAIN = _env("CHANNEL_MAIN", "「💬」main-chat")

# ── Role names ─────────────────────────────────────────────────────────
ROLE_TEMP = _env("ROLE_TEMP", "⛔ | None")
ROLE_NEW_MEMBER_ID = _env("ROLE_NEW_MEMBER_ID", 1333538137091215380, cast=int)
ROLE_MALE_ID = _env("ROLE_MALE_ID", 1333113498669940904, cast=int)
ROLE_FEMALE_ID = _env("ROLE_FEMALE_ID", 1333113498669940903, cast=int)
ROLE_VERIFIED = _env("ROLE_VERIFIED", "「📗」Verified")
ROLE_MEMBER = _env("ROLE_MEMBER", "🌿 | LVL 01+")

# Bot staff roles — holders get full access to every staff command,
# bypassing guild-permission checks (same as the server owner roll).
ROLE_ARCHON = _env("ROLE_ARCHON", "Archon")
ROLE_BOT_DEVELOPER = _env("ROLE_BOT_DEVELOPER", "Bot Developer")
ROLE_BOT_ADMIN = _env("ROLE_BOT_ADMIN", "Bot Admin")

# Extra Discord user IDs (comma-separated) that are always treated as bot
# staff, regardless of guild roles — e.g. the club's bot operator. Survives
# role reshuffles. Example: BOT_ADMIN_USER_IDS=407922956757499905
BOT_ADMIN_USER_IDS = {
    int(i) for i in _env("BOT_ADMIN_USER_IDS", "").split(",")
    if i.strip().isdigit()
}

# Who may control the Minecraft server (/mcstart, /mcstop, /mcrestart) — only
# these IDs plus the Archon role; deliberately NOT general bot staff, pres/VP
# or server admins. Defaults to the bot operator IDs so it works out of the
# box; set MC_CONTROL_USER_IDS to tighten or widen the list.
MC_CONTROL_USER_IDS = {
    int(i) for i in _env("MC_CONTROL_USER_IDS", _env("BOT_ADMIN_USER_IDS", ""))
    .split(",")
    if i.strip().isdigit()
}

# Roles granted /mod setname on top of bot administrators and unit heads.
# Heads are matched by name (see UNIT_HEAD_KEYWORDS), so this list only has to
# carry roles whose name says nothing about rank — the Moderator role.
# Example: SETNAME_ROLE_IDS=1587255246877622405
SETNAME_ROLE_IDS = {
    int(i) for i in _env("SETNAME_ROLE_IDS", "1587255246877622405").split(",")
    if i.strip().isdigit()
}

# Leadership roles — /setlead may replace the holders of these.
ROLE_PRESIDENT = _env("ROLE_PRESIDENT", "President")
ROLE_VICE_PRESIDENT = _env("ROLE_VICE_PRESIDENT", "Vice President")
ROLE_LEAD = _env("ROLE_LEAD", "Lead")
# Comma-separated allowlist of leader role names for /setlead.
LEADER_ROLES = [s.strip() for s in _env(
    "LEADER_ROLES", "Lead,Vice President,President").split(",") if s.strip()]

# ── Meeting admin / audience roles ─────────────────────────────────────
# Only the four bureau offices may administer meetings. Emoji decoration in
# Discord role names is stripped before comparison.
ROLE_MANAGER = _env("ROLE_MANAGER", "「👸」Manager")
MEETING_ADMIN_ROLES = frozenset(
    r.strip() for r in _env(
        "MEETING_ADMIN_ROLES",
        f"{ROLE_ARCHON},{ROLE_PRESIDENT},{ROLE_VICE_PRESIDENT},"
        f"{ROLE_MANAGER}",
    ).split(",") if r.strip()
)
MEETING_ADMIN_USER_IDS = frozenset()
MEETING_CATEGORY_ID = _env("MEETING_CATEGORY_ID", 1333113500318433397, cast=int)
MEETING_CATEGORY_NAME = _env("MEETING_CATEGORY_NAME", "[🔴] Team Meeting")
# Audience resolution for /meeting start. Roles are matched by an
# emoji-stripped, case-insensitive *keyword* so a club that renames
# "「🦾」Head of Project Unit" to "「🦾」Head of Projects Unit" still resolves,
# while @everyone and the level/bio/pings roles can never leak into a meeting.
BUREAU_OFFICE_KEYWORDS = ("archon", "president", "vice president", "manager")
UNIT_HEAD_KEYWORDS = ("head", "chief", "lead")
UNIT_MEMBER_KEYWORDS = ("member of",)
# A role is only "a club member" if it also names a unit/cell, except for the
# two catch-all membership tiers the club grants to everyone it counts.
CATCHALL_MEMBER_KEYWORDS = ("new member", "old member")
UNIT_KEYWORDS = ("unit", "cell", "club")

# Roles that should never be treated as meeting audience, whatever their name.
MEETING_EXCLUDED_ROLE_KEYWORDS = ("bot", "jockie", "easypoll", "minecraft ping")

# How many extra tagged members /meeting start may add on top of the resolved
# audience, and how many absentees the report page lists per page.
MEETING_MAX_EXTRA_MEMBERS = _env("MEETING_MAX_EXTRA_MEMBERS", 25, cast=int)
MEETING_ABSENTEE_PAGE_SIZE = _env("MEETING_ABSENTEE_PAGE_SIZE", 10, cast=int)
# Members per page in the interactive member picker. Discord caps a select menu
# at 25 options, so raising this past 25 does nothing but confuse.
MEMBER_PICKER_PAGE_SIZE = max(1, min(25, _env("MEMBER_PICKER_PAGE_SIZE", 25,
                                             cast=int)))
# Cap on per-member "you already left" deny-overwrites a lock may create.
# Discord allows 100 overwrites per channel, so the bot stays well clear of it.
MEETING_MAX_LOCKED_OUT = _env("MEETING_MAX_LOCKED_OUT", 60, cast=int)
# How many meetings the /meeting list dropdown offers. Discord rejects an app
# command with more than 25 options, so this stays at or below that.
MEETING_MAX_PICKER_OPTIONS = _env("MEETING_MAX_PICKER_OPTIONS", 25, cast=int)

# ── Behaviour ──────────────────────────────────────────────────────────
DASHBOARD_REFRESH_SECONDS = _env("DASHBOARD_REFRESH_SECONDS", 60, cast=int)
# How often the reminder scheduler wakes up to deliver due DMs (seconds).
REMINDER_POLL_SECONDS = _env("REMINDER_POLL_SECONDS", 30, cast=int)
XP_COOLDOWN_SECONDS = _env("XP_COOLDOWN_SECONDS", 60, cast=int)
XP_MIN = _env("XP_MIN", 4, cast=int)
XP_MAX = _env("XP_MAX", 12, cast=int)

# Level-up role rewards: comma-separated "level:role_id" pairs, granted
# automatically when a member reaches (or passes) the level. E.g.
# LEVEL_ROLE_REWARDS="5:111111111111111,10:222222222222222"
def _level_roles(raw: str | None) -> dict[int, int]:
    out: dict[int, int] = {}
    for part in (raw or "").split(","):
        pair = part.strip()
        if not pair or ":" not in pair:
            continue
        level_text, _, role_text = pair.partition(":")
        if level_text.strip().isdigit() and role_text.strip().isdigit():
            out[int(level_text.strip())] = int(role_text.strip())
    return out


LEVEL_ROLE_REWARDS = _level_roles(_env("LEVEL_ROLE_REWARDS", ""))

# Content-driven XP bonuses stacked on top of the base roll — still one
# credit per message under the shared cooldown, so they can't be farmed.
XP_BONUS_IMAGE = _env("XP_BONUS_IMAGE", 5, cast=int)
XP_BONUS_LINK = _env("XP_BONUS_LINK", 2, cast=int)
XP_BONUS_LONG_MSG = _env("XP_BONUS_LONG_MSG", 3, cast=int)
XP_LONG_MSG_WORDS = _env("XP_LONG_MSG_WORDS", 50, cast=int)
XP_BONUS_VOICE_NOTE = _env("XP_BONUS_VOICE_NOTE", 5, cast=int)
# Voice-channel XP: continuous accrual while connected to a voice channel,
# independent of the message cooldown; capped per day so AFK parking can't
# dominate the leaderboard.
VOICE_XP_PER_MINUTE = _env("VOICE_XP_PER_MINUTE", 2, cast=int)
VOICE_XP_DAILY_CAP = _env("VOICE_XP_DAILY_CAP", 120, cast=int)

# ── Club website ───────────────────────────────────────────────────────
WEBSITE_URL = _env("WEBSITE_URL", "https://robotics.ma")

# ── Minecraft server (Pterodactyl Client API + status ping) ────────────
MC_PTERO_URL = _env("MC_PTERO_URL", "https://panel.minecraft.bouyakhsass.com").rstrip("/")
MC_PTERO_CLIENT_KEY = _env("MC_PTERO_CLIENT_KEY", "")
MC_SERVER_ID = _env("MC_SERVER_ID", "")
MC_ADDRESS = _env("MC_ADDRESS", "")
MC_PORT = _env("MC_PORT", 25566, cast=int)
MC_SERVER_NAME = _env("MC_SERVER_NAME", "Robotics Club")

# Public BlueMap web UI, shown on the /mc status card. Blank hides the field,
# so the same build works before the map is published.
MC_MAP_URL = _env("MC_MAP_URL", "https://mc-map.alibks.dev")

# ── Minecraft → hub XP conversion ─────────────────────────────────────
# Playing the game pays Discord XP so the game is worth the time. Rate is
# hub XP per point of gameplay XP; gameplay XP accrues at 1 per 30s of active
# play, capped by the server's daily-active cap (6h), so the ratio is chosen
# against Discord's own faucets: a 3x payout puts an hour of play ~3.8x above
# realistic chat (1 msg / 5min) without making chatter pointless.
MC_XP_SYNC_ENABLED = _env("MC_XP_SYNC_ENABLED", True, cast=bool)
MC_XP_RATIO = _env("MC_XP_RATIO", 3, cast=int)
# Caps hub XP from Minecraft per member per day, independently of the server's
# active-play cap. Raising gameplay generosity must not inflate the hub
# economy, and this keeps a ratio change from retro-granting a large balance.
MC_XP_DAILY_CAP = _env("MC_XP_DAILY_CAP", 2500, cast=int)
# Conversion runs on a timer rather than inside the 30-minute profile sync so a
# profile sync outage cannot stall or double-credit payouts.
MC_XP_SYNC_SECONDS = _env("MC_XP_SYNC_SECONDS", 900, cast=int)

# Auto-assigned to every member who links a Minecraft account, so a single
# role mention pings the whole linked player base (used by /mcsession and the
# auto "someone joined" rally).
MC_PLAYER_ROLE = _env("MC_PLAYER_ROLE", "⛏️ Minecraft Player")

# How often the auto join-rally may ping the Minecraft player role (seconds).
MC_RALLY_COOLDOWN = _env("MC_RALLY_COOLDOWN", 2700, cast=int)

# ── mc-link (Discord ↔ Minecraft single sign-on) ───────────────────────
# OTP-only contract (mitigation plan §5): the bot is the only secret minter.
# The old shared AES key / code + challenge tables are gone.
# Pairing codes (pair_key, typed as /mcverify) expire after this many
# seconds (contract §5.1.6 — 5 minutes; bot-side cleanup).
MC_PAIR_KEY_TTL = _env("MC_PAIR_KEY_TTL", 300, cast=int)
# Login OTPs are valid for this many seconds at mint time (contract §5.2.4;
# must match the plugin's ttl.otp_seconds).
MC_LINK_CODE_TTL = _env("MC_LINK_CODE_TTL", 300, cast=int)
# Watcher poll interval for OTP minting / pair expiry (seconds).
MC_LINK_POLL_SECONDS = _env("MC_LINK_POLL_SECONDS", 5, cast=int)

# ── Uptime monitoring ──────────────────────────────────────────────────
# The backend's own Docker healthcheck only reads a static version string and
# passes even when the database is unreachable, so the bot polls real endpoints
# instead.
#
# CAVEAT: this bot runs on the SAME OCI host as the Appwrite backend. If that
# host dies outright, this monitor dies with it and goes silent -- which is the
# one failure it cannot report. That is what the deadman switch below is for:
# an external service watches this bot, so a silent monitor is still detected.
# Resolved by ID, not name: these channel names carry emoji and punctuation
# that are painful to type and easy to break by a rename. The ID is stable.
CHANNEL_UPTIME_ALERT_ID = _env("CHANNEL_UPTIME_ALERT_ID", "1333113500167442569", cast=int)

# Fallback only, used when the ID lookup fails (e.g. the bot left the channel).
CHANNEL_UPTIME_ALERT = _env("CHANNEL_UPTIME_ALERT", _env("CHANNEL_BOTLOG", "🤖bot-development"))

# Who to DM when the backend goes down. Comma-separated Discord user IDs.
# Defaults to the bot operator IDs so it works out of the box.
UPTIME_ALERT_USER_IDS = _env("UPTIME_ALERT_USER_IDS", _env("BOT_ADMIN_USER_IDS", ""))

UPTIME_POLL_SECONDS = _env("UPTIME_POLL_SECONDS", 60, cast=int)
# Per-request timeout. Kept well under the poll interval so a slow backend
# can't overlap the next tick.
UPTIME_TIMEOUT = _env("UPTIME_TIMEOUT", 10, cast=int)
# Consecutive failures required before alerting. Guards against paging on a
# single slow response; at the default cadence this is ~3 minutes of sustained
# failure.
UPTIME_FAILURES_BEFORE_ALERT = _env("UPTIME_FAILURES_BEFORE_ALERT", 3, cast=int)

# Deadman's switch. Point DEADMAN_URL at an external monitor (UptimeRobot,
# healthchecks.io, cronitor). The bot pings it every DEADMAN_POLL_SECONDS; if
# the pings stop, that service alerts you that the MONITOR itself is dead --
# which a plain healthcheck cannot detect, because the thing doing the
# checking is the thing that broke.
#
# Keep DEADMAN_POLL_SECONDS comfortably under the external service's grace
# period, and set that grace period to allow one restart plus slack. systemd
# has Restart=always with a 5s delay, so a crash is usually recovered before
# this ever fires; it exists for the cases auto-restart cannot fix.
#
# Empty by default: with no URL set, the deadman is simply inert and logs
# nothing. Set it to enable.
DEADMAN_URL = _env("DEADMAN_URL", "")
DEADMAN_POLL_SECONDS = _env("DEADMAN_POLL_SECONDS", 300, cast=int)

# ── Web dashboard (integrated control center) ──────────────────────────
# Runs inside the bot process on localhost; nginx reverse-proxies it.
DASHBOARD_ENABLED = _env("DASHBOARD_ENABLED", True, cast=lambda v: str(v).lower() in ("1", "true", "yes", "on"))
DASHBOARD_HOST = _env("DASHBOARD_HOST", "127.0.0.1")
DASHBOARD_PORT = _env("DASHBOARD_PORT", 8787, cast=int)
DASHBOARD_BASE_URL = _env("DASHBOARD_BASE_URL", "https://cr2.alibks.dev").rstrip("/")

# Discord OAuth2 for dashboard login (staff-only access).
DISCORD_OAUTH_CLIENT_ID = _env("DISCORD_OAUTH_CLIENT_ID", "")
DISCORD_OAUTH_CLIENT_SECRET = _env("DISCORD_OAUTH_CLIENT_SECRET", "")
DASHBOARD_SESSION_SECRET = _env("DASHBOARD_SESSION_SECRET", "")  # required in production

# Cache/message-view tuning
DASHBOARD_CACHE_TTL_SECONDS = _env("DASHBOARD_CACHE_TTL_SECONDS", 60, cast=int)
DASHBOARD_MESSAGE_PAGE_SIZE = _env("DASHBOARD_MESSAGE_PAGE_SIZE", 50, cast=int)
