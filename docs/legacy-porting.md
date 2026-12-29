# Porting the legacy `cogs/` commands

Status verified **2026-12-29** against `master` (`a8b32fa`) and the deployed
bot on `alibks` (`bot-cr.service`).

## Read this first

`cogs/` is **not loaded at boot**. Only `modules/` is.

- `core/bot.py:65` calls `ExtensionManager.load_all()`, which iterates
  `config.BASE_DIR / "modules"` and nothing else (`core/loader.py:90-113`).
- Evidence from the running bot (`journalctl -u bot-cr.service`): twelve
  `Loaded extension: modules.*` lines and **zero** `cogs.*`.
- `README.md:666` still reads `cogs/   one file per feature; auto-discovered`.
  That described the old `BOT.py` launcher. It is wrong today.

A command that exists only in `cogs/` is available neither as `/slash` nor as
`!prefix` until somebody ports it into `modules/`.

## Live surface (what members actually get)

11 top-level groups, 55 leaf commands:

```
/event  create list view rsvp cancel
/fun    8ball choose coinflip dice
/mc     status link restart
/meeting start end
/member profile leaderboard link unlink
/mod    warn history clear purge timeout kick setname audit
/report monthly
/system status sync load unload reload modules audit
/task   create view mine complete block overdue list delete
/ticket create close claim list
/verify start status panel fix-nick namesweep normalize-all
        revoke kick-unverified proposed-links
```

`modules/dashboard` ships no commands — it is the web control center.

## The three ways to make a legacy cog run — don't, on production

`_resolve_extension_name` (`core/loader.py:29`) passes any name that already
starts with `cogs.` straight through:

| Path | Effect |
|---|---|
| `/system load cogs.<name>` | loads one legacy cog, then re-syncs the tree |
| `/system reload cogs.<name>` | same, replacing a loaded copy |
| Dashboard → Modules → **enable all** | `enable_all_cogs` (`dashboard/routes.py:602`) loads every non-underscore `cogs/*.py` at once |

Do not do this on the live bot:

1. **Name collisions.** `cogs/events.py:140` declares a top-level hybrid group
   `event` and `cogs/tasks.py:271` declares `task` — the same top-level names
   as the live `modules/event` and `modules/task` groups. Discord rejects a
   tree containing two commands with the same name, so the sync that follows
   fails. `cogs/meetings.py:774` and `cogs/fun.py:317` use the same pattern.
2. **Two implementations of the same verb.** The legacy cogs carry their own
   `warn`, `create`, `list`, `profile`, `8ball` … beside the module versions.
3. **They write to different tables.** See the next section — this is the real
   hazard.

## The persistence fork (the part that actually bites)

Both layers point at the same database — `APPWRITE_DATABASE_ID`, which is
`discord_bot` in `.env` — but they are **not** the same tables. `data/store.py`
is the legacy facade; `data/db/repositories/*` is the current one.

| Concept | Legacy (`data/store.py`) | Live (`data/db/repositories`) |
|---|---|---|
| Moderation history | `modlog` (`store.log_moderation`) | `moderation_actions` |
| Warnings | `warnings` | `moderation_actions` (`mod.py`) |
| Events | `events` | `events_and_competitions` |
| Meeting attendance | `meeting_sessions` | `meeting_attendees` |
| Activity / XP | `flush_member_activity` → `discord_data` | `member_activity_stats` |
| Verification | — | `member_verifications` |

Porting `cogs/events.py` as-is would keep writing `events` while the live
`/event` commands read `events_and_competitions`: the two would never see each
other's data.

Note `data/store.py`'s module docstring still says it targets `robotics_hub`.
That predates the migration — `Store.init()` reads `config.APPWRITE_DATABASE_ID`
(`data/store.py:235`), so it is on `discord_bot` like everything else.

## Dormant inventory

35 non-underscore files in `cogs/`: 25 declare commands (146 distinct names),
10 are listener-only.

| Legacy file | Commands | Live module | Status |
|---|---|---|---|
| `fun.py` | 20 | `modules/fun` | **partial** — 4 of 20 ported (8ball, choose, coinflip, dice) |
| `moderation.py` | 19 | `modules/mod` | **partial** — warn/history/clear/purge/timeout/kick/setname/audit done; missing ban, unban, mute/unmute/untimeout, fixname, modlog, move, massmove, addrole, removerole, setlead, slowmode, lock/unlock, del |
| `meetings.py` | 14 | `modules/meeting` | **partial** — start/end only; missing create, delete, lock, unlock, last, list, schedule, cancel, endroom, servermute, undomute |
| `members.py` | 13 | `modules/member` | **partial** — profile/leaderboard/link/unlink; missing setname, setprofile, whois, hierarchy, roles, setbirthday, dashboard, notifications, linkmember, unlinkmember |
| `tasks.py` | 10 | `modules/task` | **partial** — missing assign, cancel, claim, edit, tasks |
| `engagement.py` | 8 | — | **not ported** — rank, leaderboard, levelrewards, challenge, accountage (README documents all of these) |
| `apis.py` | 8 | — | **not ported** — weather, define, meme, crypto, spacex, github, advice, lyrics |
| `stats.py` | 7 | — | **not ported** |
| `polls.py` | 6 | — | **not ported** |
| `mc_economy.py` | 5 | — | **not ported** |
| `minecraft.py` | 5 | `modules/minecraft` | **partial** — status/link/restart; missing mcstart, mcstop, mcsession |
| `music.py` | 12 | — | **not ported** — the whole player |
| `bot_admin.py` | 4 | `modules/system` | **partial** — `bot status/update/restart` vs `/system status` |
| `recordsync.py` | 4 | — | **not ported** — askname, askbirthday, syncdb, joindatesync |
| `events.py` | 3 | `modules/event` | **superseded** (see table above) |
| `cells.py` | 2 | — | **not ported** |
| `competitions.py` | 3 | — | **not ported** — now shares `events_and_competitions` |
| `mclink.py` | 2 | — | **not ported** — `/mclink` + `/mcotp` single sign-on. Distinct from `/mc link`, which only records an IGN; `grep -r mcotp modules/ core/ dashboard/` returns nothing |
| `onboarding.py` | 3 | `modules/verification` | **superseded** — join listener and name modal both live in `modules/verification`; only `admin deletemessage` is missing |
| `settings.py` | 2 | — | **not ported** — `/settings`, `/language` |
| `voice_mute.py` | 3 | — | **not ported** |
| `general.py` | 3 | — | **not ported** — `help`, `ping`, `hello` |
| `reminders.py` | 4 | — | **not ported** |
| `details_reminder.py` | 1 | — | **not ported** |
| `uptime.py` | 1 | — | **not ported** |

Listener-only (port as module event listeners, not as commands):
`birthday_tracker`, `dashboard`, `goodbye`, `jockie_nudge`, `mc_xp_sync`,
`message_expiry`, `rules`, `tickets`, `web_dashboard`, `welcome`.
`modules/ticket/views.py` already supersedes `cogs/tickets.py`.

## The porting pattern

A module is a package under `modules/` with an `__init__.py` exporting `setup`:

```
modules/<name>/
  __init__.py     from .commands import setup
  commands.py     the cog; ends with `async def setup(bot): await bot.add_cog(...)`
  service.py      pure logic, no Discord objects — this is what tests import
  views.py        buttons / modals, only if the feature needs them
```

`load_all()` picks it up automatically; `/system reload modules.<name>` then
works with no restart.

1. **Authz** — use `core/perms.py` (`require_admin`, `require_cell_leader`,
   `require_it_member`, `require_capability(Capability.X)`) or a module-local
   `commands.check`. Do not copy `cogs/_perms.py`'s `mod_perms`; it bypasses
   every guild permission for bot staff, which is wider than what the modern
   commands allow.
2. **Persistence** — a repository under `data/db/repositories/`, table ids
   taken from the table above, reached through `db_connection`. Never call
   `data/store.py` from a new module: `modules/` currently has zero
   `data.store` imports and should stay that way.
   (`dashboard/discord_api.py` still imports it — a separate loose end.)
3. **Never target `club_os`.** `DatabaseConnection._assert_writable_database`
   blocks it client-side; `club_os` is read-only by design.
4. **Tests** — `tests/test_<feature>.py`, hermetic: mock the repository, use
   `MagicMock(spec=discord.Member)` for members, and pin any club role names
   verbatim from the server (see `test_setname.py`'s `UNIT_HEAD_ROLES`).
5. **Gates** — every subcommand of a hybrid group must declare its own
   permission check. An `app_commands.Group` has no `checks`, so a decorator on
   the group never runs for slash calls; only the prefix path sees it.
6. **Verify before you push:**

   ```bash
   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv-local/bin/python -m pytest tests/ -q
   .venv-local/bin/python -m ruff check <touched files>
   ```

   Then confirm the command registered:

   ```bash
   .venv-local/bin/python -c "
   import asyncio, logging; logging.basicConfig(level=logging.ERROR)
   from core.bot import BotCR
   async def m():
       b = BotCR(); await b.setup_hook()
       print(sorted(c.name for c in b.tree.get_commands())); await b.close()
   asyncio.run(m())"
   ```

   3 tests in `tests/test_repositories.py` fail against live Appwrite on this
   machine (credentials / rate limits). They are pre-existing — confirm they
   fail the same way with your changes stashed before blaming your work.

## Known stale documentation

- `README.md:5` — "Every command works as both `!prefix` and `/slash`." Only
  the 55 live leaf commands do.
- `README.md:142` — "All commands are hybrid … `/help` / `!help` opens the
  interactive menu." There is no `help` command on the deployed bot; the menu
  lives in `cogs/general.py`, which is dormant.
- `README.md:666` — "`cogs/` … auto-discovered." It is not.
- The `## ⚡ Commands` table (`README.md:148-247`) documents the dormant
  surface as if it were live.

## Definition of done for one port

- [ ] New `modules/<name>/` package, no new `data.store` imports
- [ ] Repository written against the **live** table id from the fork table
- [ ] Every subcommand carries its own permission check
- [ ] Tests added and the full suite run
- [ ] `ruff check` clean on touched files
- [ ] Tree inspection shows the command registered
- [ ] Feature branch → `nightly` with `--no-ff`, then `master` after review
