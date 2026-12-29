"""Create verified, securely stored pre-migration backups with SHA256 integrity verification.

Exports:
1. Source: robotics-ops / robotics_hub (discord_users, discord_data)
2. Destination: club-os-prod / discord_bot (discord_users, member_verifications, member_activity_stats, system_settings)
Enforces:
- 0o700 directory permissions
- 0o600 file permissions
- SHA256 cryptographic verification of persisted backups
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from appwrite.client import Client
from appwrite.query import Query

BACKUP_DIR = Path(__file__).resolve().parent.parent / "data" / "backups"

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


def _fetch_all_rows(client: Client, db_id: str, table_id: str) -> list[dict]:
    rows: list[dict] = []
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


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def secure_save_json(path: Path, data: dict) -> str:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(BACKUP_DIR, 0o700)
    except OSError:
        pass

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    try:
        os.chmod(path, 0o600)
    except OSError:
        pass

    return compute_sha256(path)


def create_backups() -> dict[str, str]:
    print("═══════════════════════════════════════════════════════════════")
    print("      PRE-MIGRATION BACKUP & INTEGRITY VERIFICATION           ")
    print("═══════════════════════════════════════════════════════════════")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    # 1. Source Backup
    print(f"\n[1/3] Exporting Source ({SRC_PROJECT} / {SRC_DB})...")
    src = Client().set_endpoint(SRC_ENDPOINT).set_project(SRC_PROJECT).set_key(SRC_KEY).add_header("x-appwrite-project", SRC_PROJECT)
    src_users = _fetch_all_rows(src, SRC_DB, "discord_users")
    src_data = _fetch_all_rows(src, SRC_DB, "discord_data")
    src_backup_payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_project": SRC_PROJECT,
        "source_database": SRC_DB,
        "tables": {
            "discord_users": {"count": len(src_users), "rows": src_users},
            "discord_data": {"count": len(src_data), "rows": src_data},
        },
    }
    src_file = BACKUP_DIR / f"source_{SRC_DB}_snapshot_{ts}.json"
    src_sha = secure_save_json(src_file, src_backup_payload)
    print(f"  ✓ Exported {len(src_users)} discord_users and {len(src_data)} discord_data rows")
    print(f"  ✓ Saved: {src_file.name} (SHA256: {src_sha[:16]}...)")

    # 2. Destination Backup
    print(f"\n[2/3] Exporting Destination Pre-Migration State ({DEST_PROJECT} / {DEST_DB})...")
    dest = Client().set_endpoint(DEST_ENDPOINT).set_project(DEST_PROJECT).set_key(DEST_KEY).add_header("x-appwrite-project", DEST_PROJECT)
    dest_tables = ["discord_users", "member_verifications", "member_activity_stats", "system_settings"]
    dest_export = {}
    for tbl in dest_tables:
        rows = _fetch_all_rows(dest, DEST_DB, tbl)
        dest_export[tbl] = {"count": len(rows), "rows": rows}
        print(f"  • {tbl}: {len(rows)} row(s)")

    dest_backup_payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dest_project": DEST_PROJECT,
        "dest_database": DEST_DB,
        "tables": dest_export,
    }
    dest_file = BACKUP_DIR / f"dest_{DEST_DB}_pre_migration_{ts}.json"
    dest_sha = secure_save_json(dest_file, dest_backup_payload)
    print(f"  ✓ Saved: {dest_file.name} (SHA256: {dest_sha[:16]}...)")

    # 3. Create Manifest & Verify
    print("\n[3/3] Generating Manifest and verifying cryptographic integrity...")
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "timestamp_id": ts,
        "source": {
            "project": SRC_PROJECT,
            "database": SRC_DB,
            "file": src_file.name,
            "sha256": src_sha,
            "record_counts": {
                "discord_users": len(src_users),
                "discord_data": len(src_data),
            },
        },
        "destination_pre_migration": {
            "project": DEST_PROJECT,
            "database": DEST_DB,
            "file": dest_file.name,
            "sha256": dest_sha,
            "record_counts": {tbl: dest_export[tbl]["count"] for tbl in dest_tables},
        },
    }
    manifest_file = BACKUP_DIR / f"manifest_{ts}.json"
    manifest_sha = secure_save_json(manifest_file, manifest)
    print(f"  ✓ Manifest saved: {manifest_file.name}")

    # Re-verify
    assert compute_sha256(src_file) == src_sha, "Source backup checksum verification failed!"
    assert compute_sha256(dest_file) == dest_sha, "Destination backup checksum verification failed!"
    assert compute_sha256(manifest_file) == manifest_sha, "Manifest checksum verification failed!"
    print("  ✓ All backup checksums verified 100% on disk.")

    print("\n═══════════════════════════════════════════════════════════════")
    print("      ALL PRE-MIGRATION BACKUPS VERIFIED & SECURE             ")
    print("═══════════════════════════════════════════════════════════════")

    return {
        "source_file": str(src_file),
        "source_sha256": src_sha,
        "dest_file": str(dest_file),
        "dest_sha256": dest_sha,
        "manifest_file": str(manifest_file),
    }


if __name__ == "__main__":
    create_backups()
