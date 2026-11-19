"""Unit tests for migration ledger, pre-migration snapshot, and safe rollback."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

from scripts.migration_ledger import (
    capture_pre_migration_state,
    compare_records,
    rollback_from_ledger,
)


def test_compare_records_mismatches_and_ignores():
    expected = {"username": "alice", "xp": 100, "updated_at": "2026-01-01T00:00:00Z"}
    actual_match = {"username": "alice", "xp": 100, "updated_at": "2026-02-02T00:00:00Z"}
    # updated_at is ignored
    diffs = compare_records(expected, actual_match)
    assert len(diffs) == 0

    actual_mismatch = {"username": "bob", "xp": 50, "updated_at": "2026-02-02T00:00:00Z"}
    diffs_mismatch = compare_records(expected, actual_mismatch)
    assert len(diffs_mismatch) == 2
    assert any("username" in d for d in diffs_mismatch)
    assert any("xp" in d for d in diffs_mismatch)


def test_capture_pre_migration_state_and_rollback(tmp_path: Path):
    mock_client = MagicMock()

    # User 1 exists in destination with custom permissions, User 2 does not
    def mock_get(method, path, **kwargs):
        if "user_1" in path:
            return {"$id": "user_1", "username": "existing_user_1", "xp": 10, "$permissions": ["read(\"user:user_1\")"]}
        raise Exception("404 Not Found")

    mock_client.call.side_effect = mock_get

    ledger_path = capture_pre_migration_state(mock_client, "discord_bot", ["user_1", "user_2"], backup_dir=tmp_path)
    assert ledger_path.exists()

    with open(ledger_path) as f:
        data = json.load(f)

    entries = data["entries"]
    assert len(entries) == 6  # 2 users * 3 tables

    user1_entries = [e for e in entries if e["row_id"] == "user_1"]
    user2_entries = [e for e in entries if e["row_id"] == "user_2"]

    assert all(e["action"] == "UPDATE" for e in user1_entries)
    assert all(e["action"] == "INSERT" for e in user2_entries)
    assert user1_entries[0]["prior_data"]["username"] == "existing_user_1"
    assert user1_entries[0]["prior_permissions"] == ["read(\"user:user_1\")"]
    assert user2_entries[0]["prior_data"] is None
    assert user2_entries[0]["prior_permissions"] == []

    # Test Rollback
    mock_client.call.reset_mock()
    mock_client.call.side_effect = None

    result = rollback_from_ledger(mock_client, "discord_bot", ledger_path=ledger_path)
    assert result["ok"] is True
    assert result["deleted"] == 3   # 3 tables for user_2
    assert result["restored"] == 3  # 3 tables for user_1
    assert len(result["conflicts"]) == 0

    # Verify that prior_permissions were passed back to update/patch calls
    patch_calls = [c for c in mock_client.call.call_args_list if c[0][0] in ("put", "patch")]
    assert len(patch_calls) == 3
    for call in patch_calls:
        params = call[1].get("params", {})
        assert params.get("permissions") == ["read(\"user:user_1\")"]


def test_rollback_detects_concurrent_modification(tmp_path: Path):
    mock_client = MagicMock()
    ledger_path = capture_pre_migration_state(mock_client, "discord_bot", ["user_1"], backup_dir=tmp_path)

    # Simulate completed migration write
    from scripts.migration_ledger import record_entry_completion
    record_entry_completion(ledger_path, "user_1", {
        "discord_users": {"username": "migrated_user"},
        "member_verifications": {},
        "member_activity_stats": {},
    })

    # Simulate that destination record was changed concurrently after migration
    def mock_get(method, path, **kwargs):
        if "discord_users" in path:
            return {"$id": "user_1", "username": "concurrently_changed_user"}
        return {}

    mock_client.call.side_effect = mock_get

    # Rollback without force should fail with conflict
    conflict_result = rollback_from_ledger(mock_client, "discord_bot", ledger_path=ledger_path, force=False)
    assert conflict_result["ok"] is False
    assert conflict_result["error"] == "CONCURRENT_MODIFICATION_DETECTED"
    assert len(conflict_result["conflicts"]) > 0

    # Rollback with force=True should proceed
    mock_client.call.side_effect = None
    force_result = rollback_from_ledger(mock_client, "discord_bot", ledger_path=ledger_path, force=True)
    assert force_result["ok"] is True
