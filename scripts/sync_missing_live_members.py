"""Synchronization Procedure for Missing Live Guild Members.

Targets the 14 (or more) live human Discord members who joined after the legacy database was frozen.

Safety Constraints:
- Read-only audit by default (--dry-run)
- Creates missing identity records in discord_users with live Discord REST metadata
- Initializes safe default statistics (0 XP, 0 messages, 0 voice) in member_activity_stats
- Strictly leaves verification as unverified (is_verified=False, verification_step='pending')
- NEVER modifies Discord roles, NEVER modifies nicknames, NEVER sends DMs or reminders
- Zero operations against 'club_os'
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import requests
from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from appwrite.client import Client
from appwrite.exception import AppwriteException
from appwrite.query import Query

from scripts.migration_ledger import (
    BACKUP_DIR,
    capture_pre_migration_state,
    record_entry_completion,
    rollback_from_ledger,
    strip_system_fields,
)

env = dotenv_values(Path(__file__).resolve().parent.parent / ".env")
BOT_TOKEN = env.get("BOT_TOKEN")
GUILD_ID = env.get("GUILD_ID", "1333113498594574506")

DEST_ENDPOINT = env.get("APPWRITE_ENDPOINT", os.getenv("APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1"))
DEST_PROJECT = env.get("APPWRITE_PROJECT_ID", os.getenv("APPWRITE_PROJECT_ID", "club-os-prod"))
DEST_KEY = env.get("DEST_APPWRITE_API_KEY") or env.get("APPWRITE_API_KEY") or os.getenv("APPWRITE_API_KEY", "")
DEST_DB = "discord_bot"


def _assert_dest_safe(database_id: str) -> None:
    if database_id.strip().lower() == "club_os":
        raise PermissionError("CRITICAL VIOLATION: Sync script cannot target 'club_os'.")


def get_dest_client() -> Client:
    _assert_dest_safe(DEST_DB)
    dest = Client().set_endpoint(DEST_ENDPOINT).set_project(DEST_PROJECT).add_header("x-appwrite-project", DEST_PROJECT).add_header("content-type", "application/json")
    if DEST_KEY:
        dest.set_key(DEST_KEY)
    return dest


def _fetch_all_rows(client: Client, db_id: str, table_id: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    cursor: str | None = None
    while True:
        queries = [Query.limit(100), Query.order_asc("$id")]
        if cursor:
            queries.append(Query.cursor_after(cursor))
        res = client.call("get", f"/tablesdb/{db_id}/tables/{table_id}/rows", params={"queries": queries})
        batch = res.get("rows", [])
        if not batch:
            break
        rows.extend(batch)
        cursor = batch[-1]["$id"]
        if len(batch) < 100:
            break
    return rows


def fetch_live_discord_members() -> dict[str, dict[str, Any]]:
    """Fetch all human members currently in the Discord guild via REST API."""
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN missing in .env configuration.")
    headers = {"Authorization": f"Bot {BOT_TOKEN}"}
    members = {}
    after = "0"
    while True:
        url = f"https://discord.com/api/v10/guilds/{GUILD_ID}/members?limit=1000&after={after}"
        resp = requests.get(url, headers=headers)
        if resp.status_code != 200:
            break
        batch = resp.json()
        if not batch:
            break
        for m in batch:
            u = m["user"]
            if bool(u.get("bot", False)):
                continue  # Exclude bots
            uid = str(u["id"])
            members[uid] = {
                "id": uid,
                "username": u.get("username", "")[:64],
                "display_name": (u.get("global_name") or m.get("nick") or u.get("username", ""))[:64],
                "avatar": u.get("avatar"),
                "joined_at": m.get("joined_at"),
            }
        after = batch[-1]["user"]["id"]
        if len(batch) < 1000:
            break
    return members


def run_live_sync(execute: bool = False) -> dict[str, Any]:
    dest_client = get_dest_client()
    existing_dest_users = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "discord_users")}
    live_discord_humans = fetch_live_discord_members()

    missing_uids = [uid for uid in live_discord_humans if uid not in existing_dest_users]

    print("═══════════════════════════════════════════════════════════════")
    print("      LIVE GUILD MEMBER SYNCHRONIZATION PROCEDURE             ")
    print("═══════════════════════════════════════════════════════════════")
    print(f"Total live human guild members:    {len(live_discord_humans)}")
    print(f"Existing in destination database: {len(existing_dest_users)}")
    print(f"Missing live members identified:  {len(missing_uids)}")

    ledger_path = None
    if execute and missing_uids:
        ledger_path = capture_pre_migration_state(
            dest_client, DEST_DB, missing_uids, ledger_prefix="migration_ledger_sync_live"
        )
        print(f"[SNAPSHOT] Created pre-sync ledger at {ledger_path.name}")

    now_iso = datetime.now(timezone.utc).isoformat()
    processed = 0

    for uid in missing_uids:
        m = live_discord_humans[uid]
        avatar_url = f"https://cdn.discordapp.com/avatars/{uid}/{m['avatar']}.png" if m.get("avatar") else ""
        
        user_payload = {
            "user_id": uid,
            "username": m["username"],
            "display_name": m["display_name"],
            "avatar_url": avatar_url[:255],
            "bot": False,
            "joined_at": m.get("joined_at"),
            "updated_at": now_iso,
        }
        verif_payload = {
            "user_id": uid,
            "real_name": "",
            "cursive_nickname": "",
            "gender": "",
            "birthday_date": "",
            "is_verified": False,               # Strictly unverified
            "verification_step": "pending",      # Pending interactive user submission
            "reminder_count": 0,
        }
        stats_payload = {
            "user_id": uid,
            "xp": 0,
            "level": 0,
            "messages_count": 0,
            "voice_seconds": 0,
            "last_active_at": now_iso,
        }

        if execute:
            for tbl, payload in [
                ("discord_users", user_payload),
                ("member_verifications", verif_payload),
                ("member_activity_stats", stats_payload),
            ]:
                try:
                    dest_client.call(
                        "post",
                        f"/tablesdb/{DEST_DB}/tables/{tbl}/rows",
                        params={"rowId": uid, "data": payload},
                    )
                except AppwriteException as exc:
                    if exc.code == 409:
                        dest_client.call(
                            "patch",
                            f"/tablesdb/{DEST_DB}/tables/{tbl}/rows/{uid}",
                            params={"data": payload},
                        )
                    else:
                        raise
            if ledger_path:
                record_entry_completion(ledger_path, uid, {
                    "discord_users": user_payload,
                    "member_verifications": verif_payload,
                    "member_activity_stats": stats_payload,
                })
        processed += 1

    mode = "LIVE EXECUTION" if execute else "DRY RUN (NO WRITES)"
    print(f"[{mode}] Processed {processed} new live member accounts.")
    print("═══════════════════════════════════════════════════════════════")
    return {"missing_count": len(missing_uids), "processed": processed}


def run_sync_verification() -> bool:
    dest_client = get_dest_client()
    live_discord_humans = fetch_live_discord_members()

    dest_users = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "discord_users")}
    dest_verifs = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "member_verifications")}
    dest_stats = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "member_activity_stats")}

    # Read targets from sync ledger
    ledger_file = BACKUP_DIR / "latest_migration_ledger_sync_live.json"
    synced_uids = set()
    if ledger_file.exists():
        import json
        with open(ledger_file, encoding="utf-8") as f:
            ledger_data = json.load(f)
        synced_uids = {e["row_id"] for e in ledger_data.get("entries", [])}

    missing_live = set(live_discord_humans.keys()) - set(dest_users.keys())
    field_mismatches = []

    for uid in synced_uids:
        if uid not in dest_users:
            field_mismatches.append(f"User {uid} missing from discord_users")
            continue
        v = dest_verifs.get(uid, {})
        s = dest_stats.get(uid, {})
        if v.get("is_verified") is not False:
            field_mismatches.append(f"User {uid}: is_verified should be False, got {v.get('is_verified')}")
        if v.get("verification_step") != "pending":
            field_mismatches.append(f"User {uid}: verification_step should be 'pending', got {v.get('verification_step')}")
        if s.get("xp", 0) != 0:
            field_mismatches.append(f"User {uid}: xp should be 0, got {s.get('xp')}")
        if s.get("voice_seconds", 0) != 0:
            field_mismatches.append(f"User {uid}: voice_seconds should be 0, got {s.get('voice_seconds')}")

    print("═══════════════════════════════════════════════════════════════")
    print("      LIVE GUILD MEMBER SYNC VERIFICATION REPORT              ")
    print("═══════════════════════════════════════════════════════════════")
    print(f"Total live human guild members:    {len(live_discord_humans)}")
    print(f"Destination records:              {len(dest_users)} users, {len(dest_verifs)} verifs, {len(dest_stats)} stats")
    print(f"Synced accounts in ledger:         {len(synced_uids)}")
    print(f"Missing live members in dest:     {len(missing_live)}")
    print(f"Field mismatches on synced rows:  {len(field_mismatches)}")
    for m in field_mismatches[:5]:
        print(f"  [MISMATCH] {m}")

    passed = len(missing_live) == 0 and len(field_mismatches) == 0
    print(f"Verification Status: {'PASSED (100% Live Guild Parity)' if passed else 'INCOMPLETE'}")
    print("═══════════════════════════════════════════════════════════════")
    return passed


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync missing live Discord guild members into destination database")
    parser.add_argument("--dry-run", action="store_true", help="Preview missing members without making changes")
    parser.add_argument("--execute", action="store_true", help="Execute insertion of missing live members")
    parser.add_argument("--verify", action="store_true", help="Verify all live members exist with default safe attributes")
    parser.add_argument("--rollback", action="store_true", help="Rollback live member sync using latest_migration_ledger_sync_live.json")
    parser.add_argument("--force", action="store_true", help="Force rollback if concurrent changes detected")
    args = parser.parse_args()

    if args.verify:
        run_sync_verification()
    elif args.rollback:
        dest_client = get_dest_client()
        ledger_path = BACKUP_DIR / "latest_migration_ledger_sync_live.json"
        res = rollback_from_ledger(dest_client, DEST_DB, ledger_path=ledger_path, force=args.force)
        if not res.get("ok"):
            print(f"[ROLLBACK ABORTED] {res.get('error')}: {len(res.get('conflicts', []))} concurrent changes.")
        else:
            print(f"[ROLLBACK] Successfully reverted live sync: deleted {res['deleted']} rows, restored {res['restored']} prior rows.")
    elif args.execute:
        run_live_sync(execute=True)
    else:
        run_live_sync(execute=False)


if __name__ == "__main__":
    main()
