"""Batch 2 Migration Package: Migrate the remaining 155 source discord_users accounts.

Mutually Exclusive Breakdown:
- 130 accounts with full discord_data
- 25 accounts without discord_data (recent joiners; initialized with default zero stats)

Features:
- Preserves Batch 1 (25 accounts) and synthetic test user (999999999999999999)
- Independent snapshot and rollback ledger: migration_ledger_batch2_<ts>.json
- Strict database isolation: zero operations against 'club_os'
- Operations: --dry-run, --execute, --verify, --rollback, --force
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from appwrite.client import Client
from appwrite.exception import AppwriteException
from appwrite.query import Query

from data.names import has_cursive
from modules.verification.service import build_cursive_nickname
from scripts.migration_ledger import (
    BACKUP_DIR,
    capture_pre_migration_state,
    compare_records,
    record_entry_completion,
    rollback_from_ledger,
    strip_system_fields,
)

SRC_ENDPOINT = os.getenv("SRC_APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1")
SRC_PROJECT = os.getenv("SRC_APPWRITE_PROJECT", "robotics-ops")
SRC_KEY = os.getenv(
    "SRC_APPWRITE_API_KEY",
    os.getenv("LEGACY_APPWRITE_API_KEY", ""),
)
SRC_DB = "robotics_hub"

DEST_ENDPOINT = os.getenv("APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1")
DEST_PROJECT = os.getenv("APPWRITE_PROJECT_ID", "club-os-prod")
DEST_KEY = os.getenv("DEST_APPWRITE_API_KEY", os.getenv("APPWRITE_API_KEY", ""))
DEST_DB = "discord_bot"

EXCLUDED_BOT_IDS = {"1333607200618451034", "411916947773587456"}


def _assert_dest_safe(database_id: str) -> None:
    if database_id.strip().lower() == "club_os":
        raise PermissionError("CRITICAL VIOLATION: Migration script cannot target 'club_os'.")


def get_clients() -> tuple[Client, Client]:
    _assert_dest_safe(DEST_DB)
    src = Client().set_endpoint(SRC_ENDPOINT).set_project(SRC_PROJECT).set_key(SRC_KEY).add_header("x-appwrite-project", SRC_PROJECT)
    dest = Client().set_endpoint(DEST_ENDPOINT).set_project(DEST_PROJECT).add_header("x-appwrite-project", DEST_PROJECT).add_header("content-type", "application/json")
    if DEST_KEY:
        dest.set_key(DEST_KEY)
    return src, dest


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


def transform_user_record(u: dict[str, Any], ddata: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    uid = str(u["$id"])
    username = str(u.get("username", ""))
    display_name = str(u.get("display_name", "") or username)
    now_iso = datetime.now(timezone.utc).isoformat()
    ddata = ddata or {}

    real_name = str(ddata.get("real_name") or "")
    curs_nick = display_name if has_cursive(display_name) else (build_cursive_nickname(real_name) if real_name else "")
    # In audit-only mode, we preserve existing verified state if explicitly true in source discord_data, otherwise False
    is_verif = bool(ddata.get("verified", False))

    user_payload = {
        "user_id": uid,
        "username": username[:64],
        "display_name": display_name[:64],
        "avatar_url": str(u.get("avatar_url", ""))[:255],
        "bot": bool(u.get("bot", False)),
        "joined_at": u.get("joined_at"),
        "updated_at": now_iso,
    }
    verif_payload = {
        "user_id": uid,
        "real_name": real_name[:64],
        "cursive_nickname": curs_nick[:64],
        "gender": str(ddata.get("gender") or "")[:16],
        "birthday_date": str(ddata.get("birthday") or "")[:16],
        "is_verified": is_verif,
        "verification_step": "completed" if is_verif else "pending",
        "reminder_count": 0,
    }
    stats_payload = {
        "user_id": uid,
        "xp": int(ddata.get("xp", 0)),
        "level": int(ddata.get("level", 0)),
        "messages_count": int(ddata.get("messages", 0)),
        "voice_seconds": int(ddata.get("voice_seconds", 0)),
        "last_active_at": now_iso,
    }
    return user_payload, verif_payload, stats_payload


def _upsert_row(client: Client, db_id: str, table_id: str, row_id: str, data: dict[str, Any]) -> None:
    try:
        client.call(
            "post",
            f"/tablesdb/{db_id}/tables/{table_id}/rows",
            params={"rowId": row_id, "data": data},
        )
    except AppwriteException as exc:
        if exc.code == 409:
            client.call(
                "patch",
                f"/tablesdb/{db_id}/tables/{table_id}/rows/{row_id}",
                params={"data": data},
            )
        else:
            raise


def run_batch2_migration(execute: bool = False) -> dict[str, Any]:
    src_client, dest_client = get_clients()

    src_users = _fetch_all_rows(src_client, SRC_DB, "discord_users")
    src_data_rows = {r["$id"]: r for r in _fetch_all_rows(src_client, SRC_DB, "discord_data")}

    dest_users = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "discord_users")}

    # Exclude bots and already migrated users
    pending_users = [
        u for u in src_users
        if u["$id"] not in dest_users and u["$id"] not in EXCLUDED_BOT_IDS
    ]
    already_in_dest = [u for u in src_users if u["$id"] in dest_users]

    # Mutually exclusive partition
    with_data = [u for u in pending_users if u["$id"] in src_data_rows]
    without_data = [u for u in pending_users if u["$id"] not in src_data_rows]

    print("=== BATCH 2 MIGRATION PREVIEW ===")
    print(f"Total source discord_users:       {len(src_users)}")
    print(f"Preserved already in destination: {len(already_in_dest)} (Batch 1 + test records)")
    print(f"Pending to migrate in Batch 2:    {len(pending_users)}")
    print(f"  - Accounts WITH discord_data:     {len(with_data)} (full activity stats & verif)")
    print(f"  - Accounts WITHOUT discord_data:  {len(without_data)} (default 0 stats, verif pending)")
    print(f"Sum validation:                   {len(with_data)} + {len(without_data)} = {len(pending_users)}")

    user_ids = [u["$id"] for u in pending_users]
    ledger_path = None
    if execute and user_ids:
        ledger_path = capture_pre_migration_state(
            dest_client, DEST_DB, user_ids, ledger_prefix="migration_ledger_batch2"
        )
        print(f"[SNAPSHOT] Created Batch 2 pre-migration ledger at {ledger_path.name}")

    processed = 0
    for u in pending_users:
        uid = u["$id"]
        ddata = src_data_rows.get(uid)
        u_pay, v_pay, s_pay = transform_user_record(u, ddata)

        if execute:
            _upsert_row(dest_client, DEST_DB, "discord_users", uid, u_pay)
            _upsert_row(dest_client, DEST_DB, "member_verifications", uid, v_pay)
            _upsert_row(dest_client, DEST_DB, "member_activity_stats", uid, s_pay)
            if ledger_path:
                record_entry_completion(ledger_path, uid, {
                    "discord_users": u_pay,
                    "member_verifications": v_pay,
                    "member_activity_stats": s_pay,
                })
        processed += 1

    mode = "LIVE EXECUTION" if execute else "DRY RUN"
    print(f"[{mode}] Targeted: {processed} accounts | 0 Destructive Overwrites")
    return {
        "targeted": processed,
        "with_data": len(with_data),
        "without_data": len(without_data),
        "skipped": len(already_in_dest),
    }


def run_batch2_verification() -> bool:
    src_client, dest_client = get_clients()
    src_users = {r["$id"]: r for r in _fetch_all_rows(src_client, SRC_DB, "discord_users") if r["$id"] not in EXCLUDED_BOT_IDS}
    src_data = {r["$id"]: r for r in _fetch_all_rows(src_client, SRC_DB, "discord_data")}

    dest_users = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "discord_users")}
    dest_verifs = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "member_verifications")}
    dest_stats = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "member_activity_stats")}

    # Load Batch 2 ledger targets
    b2_targets = set()
    b2_ledger_file = BACKUP_DIR / "latest_migration_ledger_batch2.json"
    if b2_ledger_file.exists():
        with open(b2_ledger_file, encoding="utf-8") as f:
            b2_data = json.load(f)
        b2_targets = {e["row_id"] for e in b2_data.get("entries", [])}

    missing_in_dest = set(src_users.keys()) - set(dest_users.keys())
    batch2_field_mismatches = []

    for uid in b2_targets:
        if uid not in dest_users or uid not in src_users:
            continue
        u = src_users[uid]
        ddata = src_data.get(uid)
        exp_u, exp_v, exp_s = transform_user_record(u, ddata)

        act_u = strip_system_fields(dest_users[uid])
        act_v = strip_system_fields(dest_verifs.get(uid, {}))
        act_s = strip_system_fields(dest_stats.get(uid, {}))

        diff_u = compare_records(exp_u, act_u)
        diff_v = compare_records(exp_v, act_v)
        diff_s = compare_records(exp_s, act_s)

        if diff_u or diff_v or diff_s:
            batch2_field_mismatches.append({"user_id": uid, "users_diff": diff_u, "verif_diff": diff_v, "stats_diff": diff_s})

    print("=== BATCH 2 RECONCILIATION VERIFICATION ===")
    print(f"Source users total:    {len(src_users)}")
    print(f"Batch 2 target count:  {len(b2_targets)}")
    print(f"Destination records:   {len(dest_users)} users, {len(dest_verifs)} verifs, {len(dest_stats)} stats")
    print(f"Missing in dest:       {len(missing_in_dest)}")
    print(f"Batch 2 mismatches:    {len(batch2_field_mismatches)}")
    for m in batch2_field_mismatches:
        print(f"  [MISMATCH] {m}")

    passed = (
        len(missing_in_dest) == 0
        and len(batch2_field_mismatches) == 0
        and len(dest_users) == 181
        and len(dest_verifs) == 181
        and len(dest_stats) == 181
    )
    print(f"Verification Status: {'PASSED (100% Parity - 181 Rows Per Table)' if passed else 'INCOMPLETE'}")
    return passed


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch 2 Migration Utility (Remaining 155 discord_users)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate Batch 2 mapping and show exact counts")
    parser.add_argument("--execute", action="store_true", help="Execute live Batch 2 upserts with isolated snapshot")
    parser.add_argument("--verify", action="store_true", help="Field-level verification against source")
    parser.add_argument("--rollback", action="store_true", help="Rollback Batch 2 using latest_migration_ledger_batch2.json")
    parser.add_argument("--force", action="store_true", help="Force rollback if concurrent changes detected")
    args = parser.parse_args()

    if args.verify:
        run_batch2_verification()
    elif args.rollback:
        _, dest_client = get_clients()
        ledger_path = BACKUP_DIR / "latest_migration_ledger_batch2.json"
        res = rollback_from_ledger(dest_client, DEST_DB, ledger_path=ledger_path, force=args.force)
        if not res.get("ok"):
            print(f"[ROLLBACK ABORTED] {res.get('error')}: {len(res.get('conflicts', []))} concurrent changes.")
        else:
            print(f"[ROLLBACK] Successfully reverted Batch 2: deleted {res['deleted']} rows, restored {res['restored']} prior rows.")
    elif args.execute or args.dry_run:
        run_batch2_migration(execute=args.execute)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
