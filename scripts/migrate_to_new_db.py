"""Production-ready migration package: robotics_hub -> discord_bot (3NF/4NF).

Features:
- State-preserving rollback with pre-migration snapshots and concurrent conflict detection
- Interrupted migration recovery via real-time transaction ledger updates
- Strict database isolation: zero operations against 'club_os'
- Operations: --dry-run, --execute, --verify, --rollback, --force
"""

from __future__ import annotations

import argparse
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


def transform_user_record(u: dict[str, Any], ddata: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    uid = str(u["$id"])
    username = str(u.get("username", ""))
    display_name = str(u.get("display_name", "") or username)
    now_iso = datetime.now(timezone.utc).isoformat()
    real_name = str(ddata.get("real_name") or "")
    curs_nick = display_name if has_cursive(display_name) else (build_cursive_nickname(real_name) if real_name else "")
    is_verif = bool(ddata.get("verified", False)) or has_cursive(display_name)

    user_payload = {
        "user_id": uid, "username": username[:64], "display_name": display_name[:64],
        "avatar_url": str(u.get("avatar_url", ""))[:255], "bot": bool(u.get("bot", False)),
        "joined_at": u.get("joined_at"), "updated_at": now_iso,
    }
    verif_payload = {
        "user_id": uid, "real_name": real_name[:64], "cursive_nickname": curs_nick[:64],
        "gender": str(ddata.get("gender") or "")[:16], "birthday_date": str(ddata.get("birthday") or "")[:16],
        "is_verified": is_verif, "verification_step": "completed" if is_verif else "pending", "reminder_count": 0,
    }
    stats_payload = {
        "user_id": uid, "xp": int(ddata.get("xp", 0)), "level": int(ddata.get("level", 0)),
        "messages_count": int(ddata.get("messages", 0)), "voice_seconds": int(ddata.get("voice_seconds", 0)),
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


def _fetch_all_rows(client: Client, db_id: str, table_id: str) -> list[dict[str, Any]]:
    """Fetch all rows from a table using deterministic cursor-based pagination."""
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


def _fetch_all_discord_data(src_client: Client) -> dict[str, dict[str, Any]]:
    rows = _fetch_all_rows(src_client, SRC_DB, "discord_data")
    return {r["$id"]: r for r in rows}


def run_migration(execute: bool = False, batch_size: int = 100) -> dict[str, int]:
    src_client, dest_client = get_clients()
    users_rows = _fetch_all_rows(src_client, SRC_DB, "discord_users")
    data_rows = _fetch_all_discord_data(src_client)

    # Fetch existing destination users to ensure idempotency and preserve Batch 1
    dest_users = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "discord_users")}
    
    # Filter to pending users not yet migrated or whose data needs syncing
    pending_users = [u for u in users_rows if u["$id"] not in dest_users]
    existing_migrated = [u for u in users_rows if u["$id"] in dest_users]

    print(f"[SOURCE DISCOVERY] Total source discord_users: {len(users_rows)} | Total source discord_data: {len(data_rows)}")
    print(f"[DESTINATION AUDIT] Already migrated accounts: {len(existing_migrated)} | Pending to migrate: {len(pending_users)}")

    user_ids = [u["$id"] for u in pending_users]
    ledger_path = None
    if execute and user_ids:
        ledger_path = capture_pre_migration_state(dest_client, DEST_DB, user_ids)
        print(f"[SNAPSHOT] Created pre-migration ledger at {ledger_path.name}")

    processed = 0
    skipped = len(existing_migrated)
    for u in pending_users:
        uid = u["$id"]
        ddata = data_rows.get(uid, {})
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

    return {"users_migrated": processed, "already_migrated": skipped, "total_source": len(users_rows)}


def run_verification() -> bool:
    src_client, dest_client = get_clients()
    src_users = {r["$id"]: r for r in _fetch_all_rows(src_client, SRC_DB, "discord_users")}
    src_data = _fetch_all_discord_data(src_client)

    dest_users = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "discord_users")}
    dest_verifs = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "member_verifications")}
    dest_stats = {r["$id"]: r for r in _fetch_all_rows(dest_client, DEST_DB, "member_activity_stats")}

    src_ids = set(src_users.keys())
    dest_ids = set(dest_users.keys())

    missing_in_dest = src_ids - dest_ids
    extra_in_dest = dest_ids - src_ids

    field_mismatches: list[dict[str, Any]] = []

    for uid, u in src_users.items():
        if uid not in dest_users:
            continue
        ddata = src_data.get(uid, {})
        exp_u, exp_v, exp_s = transform_user_record(u, ddata)

        act_u = strip_system_fields(dest_users[uid])
        act_v = strip_system_fields(dest_verifs.get(uid, {}))
        act_s = strip_system_fields(dest_stats.get(uid, {}))

        diff_u = compare_records(exp_u, act_u)
        diff_v = compare_records(exp_v, act_v)
        diff_s = compare_records(exp_s, act_s)

        if diff_u or diff_v or diff_s:
            field_mismatches.append({"user_id": uid, "users_diff": diff_u, "verif_diff": diff_v, "stats_diff": diff_s})

    print("=== DATA RECONCILIATION AUDIT REPORT ===")
    print(f"Source ({SRC_DB}): {len(src_users)} users, {len(src_data)} data rows")
    print(f"Destination ({DEST_DB}): {len(dest_users)} users, {len(dest_verifs)} verifs, {len(dest_stats)} stats")
    print(f"Missing in destination: {len(missing_in_dest)} | Extra in destination: {len(extra_in_dest)}")
    print(f"Field value mismatches: {len(field_mismatches)}")

    if field_mismatches:
        for m in field_mismatches[:3]:
            print(f"  Sample mismatch [User {m['user_id']}]: {m}")

    passed = len(missing_in_dest) == 0 and len(field_mismatches) == 0 and len(dest_users) == len(dest_verifs) == len(dest_stats)
    print(f"Reconciliation Status: {'PASSED (100% Match)' if passed else 'FAILED / INCOMPLETE'}")
    return passed


def main() -> None:
    parser = argparse.ArgumentParser(description="Migration utility: robotics_hub -> discord_bot")
    parser.add_argument("--dry-run", action="store_true", help="Simulate transformation and mapping")
    parser.add_argument("--execute", action="store_true", help="Execute live upserts with pre-migration snapshot")
    parser.add_argument("--verify", action="store_true", help="Field-level reconciliation and verification")
    parser.add_argument("--rollback", action="store_true", help="Revert to pre-migration snapshot via ledger")
    parser.add_argument("--force", action="store_true", help="Force rollback even if concurrent modifications exist")
    args = parser.parse_args()

    if args.verify:
        run_verification()
    elif args.rollback:
        _, dest_client = get_clients()
        res = rollback_from_ledger(dest_client, DEST_DB, force=args.force)
        if not res.get("ok"):
            print(f"[ROLLBACK ABORTED] {res.get('error')}: {len(res.get('conflicts', []))} records were modified concurrently. Use --force to override.")
        else:
            print(f"[ROLLBACK] Reverted migration: deleted {res['deleted']} new rows, restored {res['restored']} prior rows.")
    elif args.execute or args.dry_run:
        counts = run_migration(execute=args.execute)
        mode = "LIVE EXECUTION" if args.execute else "DRY RUN"
        print(f"[{mode}] Targeted: {counts['users_migrated']} users | Preserved/Skipped: {counts['already_migrated']} | Source total: {counts['total_source']}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
