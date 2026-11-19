"""Unit tests for Batch 2 and Batch 2b transformation and safety rules."""

from __future__ import annotations

from unittest.mock import MagicMock
from scripts.migrate_batch2 import transform_user_record, EXCLUDED_BOT_IDS as B2_BOTS
from scripts.migrate_batch2b import transform_orphan_record, EXCLUDED_BOT_IDS as B2B_BOTS


def test_batch2_transform_with_data():
    u = {"$id": "111222333", "username": "alice", "display_name": "Alice In Wonderland", "joined_at": "2026-01-01"}
    d = {"real_name": "Alice Smith", "xp": 500, "level": 2, "messages": 40, "voice_seconds": 1200, "verified": True}
    u_pay, v_pay, s_pay = transform_user_record(u, d)

    assert u_pay["user_id"] == "111222333"
    assert u_pay["username"] == "alice"
    assert v_pay["real_name"] == "Alice Smith"
    assert v_pay["is_verified"] is True
    assert s_pay["xp"] == 500
    assert s_pay["messages_count"] == 40
    assert s_pay["voice_seconds"] == 1200


def test_batch2_transform_without_data():
    u = {"$id": "444555666", "username": "bob_new", "display_name": "Bob", "joined_at": "2026-11-19"}
    u_pay, v_pay, s_pay = transform_user_record(u, None)

    assert u_pay["user_id"] == "444555666"
    assert u_pay["username"] == "bob_new"
    assert v_pay["real_name"] == ""
    assert v_pay["is_verified"] is False
    assert v_pay["verification_step"] == "pending"
    assert s_pay["xp"] == 0
    assert s_pay["level"] == 0
    assert s_pay["messages_count"] == 0
    assert s_pay["voice_seconds"] == 0


def test_batch2b_transform_orphan_strictly_unverified():
    d = {
        "real_name": "Khadija El-Kacimi",
        "xp": 0,
        "level": 0,
        "messages": 0,
        "voice_seconds": 0,
        "verified": True,  # Even if True in legacy, orphan recovery must enforce audit-only
    }
    meta = {
        "username": "khadija_k",
        "display_name": "Khadija",
        "avatar": "a1b2c3d4",
        "joined_at": "2026-11-01T10:00:00Z",
    }
    u_pay, v_pay, s_pay = transform_orphan_record("1457510651470549094", d, meta)

    assert u_pay["user_id"] == "1457510651470549094"
    assert u_pay["username"] == "khadija_k"
    assert u_pay["display_name"] == "Khadija"
    assert u_pay["avatar_url"] == "https://cdn.discordapp.com/avatars/1457510651470549094/a1b2c3d4.png"
    assert v_pay["real_name"] == "Khadija El-Kacimi"
    # CRITICAL: Zero inferred verification; must be false and pending review
    assert v_pay["is_verified"] is False
    assert v_pay["verification_step"] == "pending"
    assert v_pay["reminder_count"] == 0


def test_operational_bots_excluded():
    bot1 = "1333607200618451034"
    bot2 = "411916947773587456"
    assert bot1 in B2_BOTS
    assert bot2 in B2_BOTS
    assert bot1 in B2B_BOTS
    assert bot2 in B2B_BOTS
