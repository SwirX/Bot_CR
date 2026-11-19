"""Migration ledger, pre-migration snapshot, safe rollback, and field reconciliation.

Provides state-preserving rollback, concurrent change conflict detection,
system field sanitization, and secure snapshot storage with 0o600 permissions.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from appwrite.client import Client

BACKUP_DIR = Path(__file__).resolve().parent.parent / "data" / "backups"
TABLES = ("discord_users", "member_verifications", "member_activity_stats")


def strip_system_fields(data: dict[str, Any] | None) -> dict[str, Any]:
    """Strip all Appwrite internal system metadata attributes ($id, $createdAt, etc.)."""
    if not data:
        return {}
    return {k: v for k, v in data.items() if not k.startswith("$")}


def secure_write_json(file_path: Path, payload: dict[str, Any]) -> None:
    """Save JSON with restricted 0o600 file permissions and 0o700 directory permissions."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(BACKUP_DIR, 0o700)
    except OSError:
        pass

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    try:
        os.chmod(file_path, 0o600)
    except OSError:
        pass


def capture_pre_migration_state(
    dest_client: Client,
    dest_db: str,
    user_ids: list[str],
    backup_dir: Path | None = None,
    ledger_prefix: str = "migration_ledger",
) -> Path:
    """Snapshot existing destination records before migration and persist ledger."""
    target_dir = backup_dir or BACKUP_DIR
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    ledger_file = target_dir / f"{ledger_prefix}_{ts}.json"
    latest_file = target_dir / ("latest_ledger.json" if ledger_prefix == "migration_ledger" else f"latest_{ledger_prefix}.json")

    ledger: list[dict[str, Any]] = []

    for uid in user_ids:
        for tbl in TABLES:
            path = f"/tablesdb/{dest_db}/tables/{tbl}/rows/{uid}"
            existing_row = None
            existing_perms: list[str] = []
            try:
                res = dest_client.call("get", path)
                existing_row = strip_system_fields(res)
                existing_perms = list(res.get("$permissions", []))
            except Exception:
                existing_row = None
                existing_perms = []

            ledger.append({
                "table": tbl,
                "row_id": uid,
                "action": "UPDATE" if existing_row else "INSERT",
                "prior_data": existing_row,
                "prior_permissions": existing_perms,
                "status": "pending",
                "applied_data": None,
            })

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dest_database": dest_db,
        "total_targets": len(user_ids),
        "status": "in_progress",
        "entries": ledger,
    }

    secure_write_json(ledger_file, summary)
    secure_write_json(latest_file, summary)
    return ledger_file


def record_entry_completion(ledger_path: Path, row_id: str, applied_data: dict[str, dict[str, Any]]) -> None:
    """Mark entries for a given user as successfully written to support resume on interruption."""
    if not ledger_path.exists():
        return
    try:
        with open(ledger_path, encoding="utf-8") as f:
            data = json.load(f)

        for entry in data.get("entries", []):
            if entry["row_id"] == row_id:
                entry["status"] = "completed"
                tbl = entry["table"]
                if tbl in applied_data:
                    entry["applied_data"] = strip_system_fields(applied_data[tbl])

        secure_write_json(ledger_path, data)
        stem = ledger_path.stem
        latest_name = "latest_ledger.json"
        if "batch" in stem.lower():
            prefix = "_".join(stem.split("_")[:-2])
            latest_name = f"latest_{prefix}.json"
        secure_write_json(ledger_path.parent / latest_name, data)
    except Exception:
        pass


def rollback_from_ledger(
    dest_client: Client,
    dest_db: str,
    ledger_path: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Revert destination to pre-migration state with concurrent change conflict detection."""
    path = ledger_path or (BACKUP_DIR / "latest_ledger.json")
    if not path.exists():
        raise FileNotFoundError(f"No migration ledger found at {path}")

    with open(path, encoding="utf-8") as f:
        payload = json.load(f)

    entries = payload.get("entries", [])
    restored = 0
    deleted = 0
    conflicts: list[dict[str, Any]] = []

    # Check for concurrent changes first
    if not force:
        for entry in entries:
            tbl = entry["table"]
            row_id = entry["row_id"]
            action = entry["action"]
            applied_data = entry.get("applied_data")

            if applied_data:
                try:
                    current_res = dest_client.call("get", f"/tablesdb/{dest_db}/tables/{tbl}/rows/{row_id}")
                    clean_current = strip_system_fields(current_res)
                    # If current row differs from what migration wrote, concurrent modification happened!
                    diffs = compare_records(applied_data, clean_current)
                    if diffs:
                        conflicts.append({"table": tbl, "row_id": row_id, "diffs": diffs})
                except Exception:
                    pass

        if conflicts:
            return {
                "ok": False,
                "error": "CONCURRENT_MODIFICATION_DETECTED",
                "conflicts": conflicts,
                "deleted": 0,
                "restored": 0,
            }

    # Execute rollback
    for entry in entries:
        tbl = entry["table"]
        row_id = entry["row_id"]
        action = entry["action"]
        prior_data = entry.get("prior_data")

        try:
            if action == "INSERT":
                dest_client.call("delete", f"/tablesdb/{dest_db}/tables/{tbl}/rows/{row_id}")
                deleted += 1
            elif action == "UPDATE" and prior_data:
                clean_prior = strip_system_fields(prior_data)
                params: dict[str, Any] = {"data": clean_prior}
                prior_perms = entry.get("prior_permissions")
                if prior_perms:
                    params["permissions"] = prior_perms
                dest_client.call("patch", f"/tablesdb/{dest_db}/tables/{tbl}/rows/{row_id}", params=params)
                restored += 1
        except Exception:
            pass

    return {"ok": True, "deleted": deleted, "restored": restored, "conflicts": []}


def compare_records(expected: dict[str, Any], actual: dict[str, Any], ignore_keys: set[str] | None = None) -> list[str]:
    """Compare fields and return list of discrepancy descriptions."""
    ignore = ignore_keys or {"updated_at", "last_active_at", "joined_at"}
    diffs = []
    for k, exp_val in expected.items():
        if k in ignore or k.startswith("$"):
            continue
        act_val = actual.get(k)
        if act_val != exp_val:
            diffs.append(f"{k}: expected={exp_val!r}, actual={act_val!r}")
    return diffs
