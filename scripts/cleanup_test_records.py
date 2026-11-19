"""Safely clean up temporary test records from discord_bot operational database.

Targets ONLY explicitly whitelisted test rows:
- ID '999999999999999999' across discord_users, member_verifications, member_activity_stats
- Key 'test_run_key' across system_settings
- Any row ID starting with 'test_' or 'validation_probe_' or 'stg2_probe_'

STRICT INVARIANT: Real member Discord Snowflake IDs and migrated data are strictly immutable.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import config
from appwrite.exception import AppwriteException
from data.db.connection import DatabaseConnection


TEST_IDS_WHITELIST = {
    "999999999999999999",
    "test_run_key",
}

TEST_PREFIXES_WHITELIST = (
    "test_",
    "validation_probe_",
    "stg2_probe_",
)

TABLES_TO_SCAN = [
    "discord_users",
    "member_verifications",
    "member_activity_stats",
    "system_settings",
]


def is_safe_test_row(row_id: str) -> bool:
    """Return True ONLY if row_id matches the strict test whitelist."""
    if row_id in TEST_IDS_WHITELIST:
        return True
    return any(row_id.startswith(pfx) for pfx in TEST_PREFIXES_WHITELIST)


async def main() -> int:
    parser = argparse.ArgumentParser(description="Clean up test records from discord_bot.")
    parser.add_argument("--dry-run", action="store_true", default=False, help="List records without deleting")
    parser.add_argument("--execute", action="store_true", default=False, help="Perform safe deletion")
    args = parser.parse_args()

    if not args.dry_run and not args.execute:
        print("Usage: python scripts/cleanup_test_records.py [--dry-run | --execute]")
        return 1

    print("=" * 65)
    print("      DISCORD_BOT TEMPORARY TEST RECORD CLEANUP UTILITY        ")
    print("=" * 65)
    print(f"Target Database: {config.APPWRITE_DATABASE_ID}")
    print(f"Mode:            {'EXECUTE (LIVE DELETION)' if args.execute else 'DRY RUN (AUDIT ONLY)'}")
    print("-" * 65)

    conn = DatabaseConnection()
    conn.initialize()

    total_identified = 0
    total_deleted = 0
    errors = 0

    for table in TABLES_TO_SCAN:
        print(f"\nScanning table '{table}'...")
        try:
            from appwrite.query import Query
            rows = await conn.list_rows(table, queries=[Query.limit(100)])
            test_rows = [r for r in rows if is_safe_test_row(str(r.get("$id", "")))]

            if not test_rows:
                print(f"  • No test records found in '{table}' (clean)")
                continue

            for r in test_rows:
                rid = str(r["$id"])
                total_identified += 1
                if args.execute:
                    try:
                        await conn.delete_row(table, rid)
                        total_deleted += 1
                        print(f"  ✓ DELETED test row '{rid}' from '{table}'")
                    except Exception as del_exc:
                        print(f"  ✗ Failed to delete '{rid}' from '{table}': {del_exc}")
                        errors += 1
                else:
                    print(f"  [DRY-RUN] Found whitelisted test row '{rid}' (Safe to delete)")

        except Exception as exc:
            print(f"  ✗ Error scanning table '{table}': {exc}")
            errors += 1

    print("\n" + "=" * 65)
    print(f"Cleanup Summary: Identified {total_identified} test records.")
    if args.execute:
        print(f"Successfully deleted {total_deleted} records ({errors} errors).")
    else:
        print("Dry run completed. No modifications were made to the database.")
    print("=" * 65)

    return 1 if errors else 0


if __name__ == "__main__":
    code = asyncio.run(main())
    sys.exit(code)
