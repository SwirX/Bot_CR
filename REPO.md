# Bot_CR repository notes (verified 2026-12-29)

Central Discord bot for the Robotics Club: onboarding, engagement,
moderation, meetings and reporting, backed by Appwrite TablesDB.

## Orientation

- `BOT.py` — entrypoint: single-instance lock, logging, `BotCR`, keep-alive server.
- `config.py` — every knob is an env var; `.env.example` documents them.
- `core/bot.py` — `BotCR` service container and lifecycle.
- `core/loader.py` — `ExtensionManager`; `load_all()` scans **`modules/` only**.
- `core/perms.py` — capability hierarchy (`REGULAR` → `VERIFIED` → `IT_MEMBER`
  → `CELL_LEADER` → `ADMIN` → `SYSADMIN`) and the `require_*` checks.
- `modules/` — **the only code loaded at boot**: 12 feature packages, 11
  top-level command groups, 55 leaf commands.
- `cogs/` — legacy, **not loaded**. Read `docs/legacy-porting.md` first.
- `data/db/` — current persistence: `DatabaseConnection`, repositories,
  `MemoryCache`, service-identity `auth_manager`.
- `data/store.py` — legacy flat facade over the same database. Still imported
  by `dashboard/discord_api.py`; new code must not add callers.
- `dashboard/` — web control center (`cr2.alibks.dev`) and its routes/views.
- `functions/fn_get_member/` — Appwrite Function: read-only club-member lookup.
- `tests/` — hermetic unit tests. `scripts/` — provisioning, migration, checks.
- `docs/` — feature notes plus `docs/legacy-porting.md` (the porting handoff).

## Data layer

- Appwrite project `club-os-prod`, database `discord_bot`
  (`APPWRITE_DATABASE_ID`); 13 normalized tables.
- `club_os` is **read-only**. `DatabaseConnection._assert_writable_database`
  blocks mutations client-side on top of server-enforced permissions.
- Service identity (`data/db/auth_manager.py`) mints scoped JWTs, so no
  project-wide write key exists in the bot runtime.
- `functions/fn_get_member` exposes only `get_member_by_id` and
  `lookup_member_by_name`, rate limited to 60 req/min with a field whitelist.

**The persistence fork matters when porting.** `data/store.py` and
`data/db/repositories/*` target the same database but *different tables* —
`modlog` vs `moderation_actions`, `events` vs `events_and_competitions`,
`meeting_sessions` vs `meeting_attendees`. The full mapping is in
`docs/legacy-porting.md`.

## Verification

Real name required on join; Mathematical Bold Script cursive nickname built by
`data/names.py` / `modules/verification/service.py`. Verification state is
decoupled from nickname compliance. The reminder engine escalates to
`deadline_expired_pending_kick` but never auto-kicks: `/verify kick-unverified`
is `dry_run=True` unless explicitly confirmed.

Staff can assign a name by hand with `/mod setname <member> <name>` — allowed
for unit heads, the `SETNAME_ROLE_IDS` roles (default: Moderator) and bot
administrators.

## Commands

Live surface: `/event /fun /mc /meeting /member /mod /report /system /task
/ticket /verify`. `modules/dashboard` registers none — it is the web server.

## Known-stale README sections

`README.md` has been corrected for the command table, the project structure
and the quality gates (2026-12-29), but the sections below still describe
features that are **not loaded**. They need updating — do not trust them as a
description of the running bot. Line numbers are as of `nightly` `9905626`.

| Line | Section | Why it is stale |
|---|---|---|
| 400 | `## ⛏️ Minecraft server bridge (/minecraft)` | the live group is `/mc`, not `/minecraft` |
| 454 | `### 🔐 mc-link (… /mclink)` | documents the full OTP single sign-on flow; `grep -r mcotp modules/ core/ dashboard/` returns nothing, so none of it is wired up |
| 504 | `### 🔄 /bot status update checker` | `bot status` lives in dormant `cogs/bot_admin.py`; the live equivalent is `/system status` |
| 669 | `## 🌐 Languages (/settings, /language)` | neither command exists in `modules/` — the whole section is dormant |
| 691 | `## 🚀 Deploy (Render)` | the actual deploy is systemd on the OCI host (`deploy/bot-cr.service`); `render.yaml` is not what runs |

`## ✨ Features` (line 11) and `## ⚡ Commands` (line 142) have not been
audited line by line either — only the command table there was rewritten.

The authoritative inventory of what is dormant lives in
[`docs/legacy-porting.md`](docs/legacy-porting.md).

## Tests

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv-local/bin/python -m pytest tests/ -q
```

**291 passed**, plus 3 pre-existing failures in `tests/test_repositories.py`
that reach live Appwrite (credentials / rate limits). Confirm they fail the
same way with your changes stashed before blaming your work.

Lint: `.venv-local/bin/python -m ruff check <files>`. The baseline is not
clean, so compare against `git stash` rather than expecting zero findings.

## Migration package

```bash
.venv-local/bin/python scripts/migrate_to_new_db.py --dry-run     # preview
.venv-local/bin/python scripts/migrate_to_new_db.py --verify      # reconcile
.venv-local/bin/python scripts/migrate_to_new_db.py --execute     # needs approval
.venv-local/bin/python scripts/migrate_to_new_db.py --rollback    # undo
```

`--execute` must not run without explicit approval.
