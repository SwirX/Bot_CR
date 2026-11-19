import asyncio
from unittest.mock import AsyncMock, MagicMock
from modules.verification.service import build_cursive_nickname, is_member_verified, to_cursive
from modules.verification.reminders import evaluate_unverified_member


def test_cursive_transform():
    plain = "Hamza Tahiri"
    cursive = to_cursive(plain)
    assert cursive != plain
    assert "𝓗" in cursive
    assert "𝓣" in cursive

    # Non-Latin / arabic characters pass through unharmed
    mixed = "Hamza حمزة"
    cursive_mixed = to_cursive(mixed)
    assert "حمزة" in cursive_mixed

    nick = build_cursive_nickname("yassine benjelloun")
    assert nick.startswith("𝓨𝓪𝓼𝓼𝓲𝓷𝓮")


def test_member_verification_cursive_requirement():
    member = MagicMock()
    member.nick = "StandardName"
    member.roles = [MagicMock(name="「📗」Verified")]
    # Without cursive nickname, cannot be considered verified
    assert is_member_verified(member) is False

    # With cursive nickname
    member.nick = to_cursive("Hamza Tahiri")
    role = MagicMock()
    role.name = "「📗」Verified"
    member.roles = [role]
    assert is_member_verified(member, {"is_verified": True}) is True


def test_verification_audit_only_mode_suppression():
    async def _run():
        member = MagicMock()
        member.bot = False
        member.id = 123456789
        member.nick = "UnverifiedGuy"
        member.roles = []
        member.send = AsyncMock()
        member.kick = AsyncMock()

        users_repo = MagicMock()
        users_repo.get_verification = AsyncMock(return_value=None)
        users_repo.update_verification_reminder = AsyncMock()

        mod_repo = MagicMock()
        mod_repo.log_action = AsyncMock()

        import config
        saved = config.VERIFICATION_AUDIT_ONLY_MODE
        try:
            config.VERIFICATION_AUDIT_ONLY_MODE = True
            outcome = await evaluate_unverified_member(member, users_repo, mod_repo)
            assert outcome == "audit_only_evaluated"
            member.send.assert_not_called()
            member.kick.assert_not_called()
            users_repo.update_verification_reminder.assert_not_called()
        finally:
            config.VERIFICATION_AUDIT_ONLY_MODE = saved

    asyncio.run(_run())


def test_unverified_reminder_and_threat_escalation():
    async def _run():
        import config
        saved = config.VERIFICATION_AUDIT_ONLY_MODE
        config.VERIFICATION_AUDIT_ONLY_MODE = False
        try:
            member = MagicMock()
            member.bot = False
            member.id = 123456789
            member.nick = "UnverifiedGuy"
            member.roles = []
            member.send = AsyncMock()

            users_repo = MagicMock()
            users_repo.get_verification = AsyncMock(return_value=None)
            users_repo.update_verification_reminder = AsyncMock()

            mod_repo = MagicMock()
            mod_repo.log_action = AsyncMock()

            # Step 1: First reminder
            outcome1 = await evaluate_unverified_member(member, users_repo, mod_repo)
            assert outcome1 == "prompted_level_1"
            users_repo.update_verification_reminder.assert_called_once()
            args = users_repo.update_verification_reminder.call_args[1]
            assert args["reminder_count"] == 1
            assert args["step"] == "reminder_1"

            # Step 2: Second reminder escalates to threat with 24h deadline
            users_repo.get_verification = AsyncMock(return_value={"reminder_count": 1, "is_verified": False})
            outcome2 = await evaluate_unverified_member(member, users_repo, mod_repo)
            assert outcome2 == "prompted_level_2"
            args2 = users_repo.update_verification_reminder.call_args[1]
            assert args2["step"] == "warning_threat"
            assert args2["threat_deadline_iso"] is not None

            # Step 3: Expired deadline without moderator approval MUST NOT kick
            users_repo.get_verification = AsyncMock(return_value={
                "reminder_count": 2,
                "is_verified": False,
                "threat_deadline": "2020-01-01T00:00:00+00:00",
            })
            member.kick = AsyncMock()
            outcome3 = await evaluate_unverified_member(member, users_repo, mod_repo, moderator_approved_kick=False)
            assert outcome3 == "deadline_expired_pending_kick"
            member.kick.assert_not_called()

            # Step 4: Explicit moderator approval executes kick and records moderator ID
            outcome4 = await evaluate_unverified_member(
                member, users_repo, mod_repo,
                moderator_approved_kick=True,
                moderator_id=407922956757499905,
            )
            assert outcome4 == "kicked"
            member.kick.assert_called_once()
        finally:
            config.VERIFICATION_AUDIT_ONLY_MODE = saved

    asyncio.run(_run())
