"""Unit tests for the verification state machine and nickname decoupling."""

from unittest.mock import MagicMock
from modules.verification.service import (
    VerificationState,
    can_transition,
    is_member_verified,
    is_nickname_compliant,
    build_cursive_nickname,
)


def test_verification_state_transitions():
    # Valid transitions
    assert can_transition(VerificationState.UNVERIFIED, VerificationState.PENDING) is True
    assert can_transition(VerificationState.PENDING, VerificationState.VERIFIED) is True
    assert can_transition(VerificationState.VERIFIED, VerificationState.SUSPENDED) is True
    assert can_transition(VerificationState.SUSPENDED, VerificationState.VERIFIED) is True
    assert can_transition(VerificationState.VERIFIED, VerificationState.REVOKED) is True

    # Invalid transitions
    assert can_transition(VerificationState.UNVERIFIED, VerificationState.SUSPENDED) is False
    assert can_transition(VerificationState.REJECTED, VerificationState.SUSPENDED) is False


def test_decoupled_nickname_and_verification():
    member = MagicMock()
    member.nick = "PlainName"
    member.roles = []

    # Member is verified in database record, even if their nickname is plain text!
    verif_record = {"is_verified": True, "verification_step": "verified", "real_name": "Hamza Alami"}
    assert is_member_verified(member, verif_record) is True
    # But their nickname is not compliant
    assert is_nickname_compliant(member) is False

    # Formatting nickname converts to cursive
    cursive = build_cursive_nickname("Hamza Alami")
    assert cursive == "𝓗𝓪𝓶𝔃𝓪 𝓐𝓵𝓪𝓶𝓲"
    member.nick = cursive
    assert is_nickname_compliant(member) is True
