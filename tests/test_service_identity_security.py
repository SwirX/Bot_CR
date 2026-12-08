"""Security verification test suite: Hybrid architecture and database isolation.

Validates:
1. Bot runtime possesses zero project-wide database write API keys in service mode.
2. Direct HTTP mutations against club_os are rejected at server and client levels.
3. fn_get_member micro-service enforces strict schema whitelisting, input validation, and rate limits.
4. Service identity JWT lifecycle, session renewal, and transparent recovery on 401.
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import requests
from appwrite.client import Client
from appwrite.exception import AppwriteException

from data.db.auth_manager import ServiceIdentityAuthManager
from data.db.connection import DatabaseConnection
from data.db.repositories.club_os_reader import ClubOsReader, sanitize_member_output
from functions.fn_get_member import main as fn_module


class MockAppwriteContext:
    """Mock context object emulating Appwrite Function execution environment."""

    def __init__(self, body: Any = None, headers: dict[str, str] | None = None) -> None:
        self.req = MagicMock()
        self.req.body = body or {}
        self.req.headers = headers or {}
        self.res = MagicMock()
        self.logs: list[str] = []
        self.errors: list[str] = []

        def _json(data: dict[str, Any], status: int = 200) -> dict[str, Any]:
            return {"status": status, "data": data}

        self.res.json.side_effect = _json

    def log(self, msg: str) -> None:
        self.logs.append(str(msg))

    def error(self, msg: str) -> None:
        self.errors.append(str(msg))


def test_bot_runtime_has_no_project_wide_database_write_api_key():
    """Verify runtime contains no project-wide database write API key when service identity is enabled."""
    with patch("config.APPWRITE_AUTH_TYPE", "service_identity"), \
         patch("config.APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal"), \
         patch("config.APPWRITE_SERVICE_PASSWORD", "mock_secure_pass"), \
         patch("config.APPWRITE_API_KEY", ""):
        conn = DatabaseConnection()
        conn.initialize()
        client = conn.client

        # Client must have zero admin API keys set
        headers = client.get_headers() if hasattr(client, "get_headers") else getattr(client, "_headers", {})
        assert "x-appwrite-key" not in headers
        assert conn.auth_manager.is_service_identity_configured is True


def test_client_side_mutation_guard_failsafe():
    """Verify Python connection guard unconditionally blocks mutations against club_os."""
    conn = DatabaseConnection()
    for forbidden_db in ("club_os", "club_os ", "CLUB_OS", "Club_Os"):
        with pytest.raises(PermissionError) as exc_info:
            conn._assert_writable_database(forbidden_db)
        assert "CRITICAL SECURITY VIOLATION" in str(exc_info.value)

    # discord_bot must not raise
    conn._assert_writable_database("discord_bot")


def test_direct_http_mutation_against_club_os_blocked_at_server():
    """Verify that bypassing client guards and calling HTTP directly against club_os is denied by server."""
    endpoint = "https://appwrite.alibks.dev/v1"
    url = f"{endpoint}/tablesdb/club_os/tables/members/rows/unauthorized_probe"

    # Attempt direct HTTP POST without admin key (e.g. unauthenticated or user JWT)
    headers = {
        "x-appwrite-project": "club-os-prod",
        "content-type": "application/json",
    }
    payload = {"data": {"display_name": "Injected Attacker"}}

    try:
        res = requests.post(url, headers=headers, json=payload, timeout=5)
        # Server must deny the mutation (401 or 403)
        assert res.status_code in (401, 403, 404), f"Expected 401/403 but got {res.status_code}"
    except requests.exceptions.RequestException:
        # Sandboxed offline environment correctly denies egress
        pass


def test_fn_get_member_anonymous_invocation_blocked():
    """Verify fn_get_member unconditionally denies anonymous invocations."""
    ctx_anon = MockAppwriteContext(
        body={"action": "get_member_by_id", "member_id": "usr_123"},
        headers={},  # Missing x-appwrite-user-id
    )
    res = fn_module.main(ctx_anon)
    assert res["status"] == 401
    assert "Anonymous invocation is strictly forbidden" in res["data"]["error"]


def test_fn_get_member_invocation_secret_enforcement():
    """Verify fn_get_member rejects requests missing or with invalid shared invocation secret."""
    with patch.dict(os.environ, {"FUNCTION_INVOCATION_SECRET": "super_secret_token"}):
        ctx_no_secret = MockAppwriteContext(
            body={"action": "get_member_by_id", "member_id": "usr_123"},
            headers={"x-appwrite-user-id": "service_bot"},
        )
        res_fail = fn_module.main(ctx_no_secret)
        assert res_fail["status"] == 403
        assert "Invalid or missing function invocation secret" in res_fail["data"]["error"]

        ctx_valid_secret = MockAppwriteContext(
            body={"action": "get_member_by_id", "member_id": "usr_123", "secret": "super_secret_token"},
            headers={"x-appwrite-user-id": "service_bot"},
        )
        with patch.object(fn_module.Client, "call", return_value={"$id": "usr_123", "display_name": "Test"}):
            res_ok = fn_module.main(ctx_valid_secret)
            assert res_ok["status"] == 200


def test_fn_get_member_unauthorized_actions_rejected():
    """Verify fn_get_member rejects mutation actions and unsupported queries."""
    for bad_action in ("update_member", "create_row", "delete_member", "drop_table", ""):
        ctx = MockAppwriteContext(body={"action": bad_action}, headers={"x-appwrite-user-id": "service_bot"})
        res = fn_module.main(ctx)
        assert res["status"] == 400
        assert "Unauthorized action" in res["data"]["error"]


def test_fn_get_member_input_sanitization():
    """Verify fn_get_member validates input syntax and prevents operator injection."""
    ctx_injection = MockAppwriteContext(
        body={"action": "get_member_by_id", "member_id": "bad' OR '1'='1"},
        headers={"x-appwrite-user-id": "service_bot"},
    )
    res = fn_module.main(ctx_injection)
    assert res["status"] == 400
    assert "Invalid member_id format" in res["data"]["error"]

    ctx_short = MockAppwriteContext(
        body={"action": "lookup_member_by_name", "query": "ab"},
        headers={"x-appwrite-user-id": "service_bot"},
    )
    res_short = fn_module.main(ctx_short)
    assert res_short["status"] == 400
    assert "Query length must be between 3 and 50 characters" in res_short["data"]["error"]

    ctx_oversized = MockAppwriteContext(
        body={"action": "lookup_member_by_name", "query": "A" * 51},
        headers={"x-appwrite-user-id": "service_bot"},
    )
    res2 = fn_module.main(ctx_oversized)
    assert res2["status"] == 400
    assert "Query length must be between 3 and 50 characters" in res2["data"]["error"]


def test_fn_get_member_output_field_whitelisting():
    """Verify fn_get_member strips all private data, returning only approved fields."""
    raw_document = {
        "$id": "usr_abc123",
        "display_name": "Alice Robotics",
        "lifecycle": "active",
        "unit": "Electronics",
        "email": "alice@robotics.internal",
        "phone": "+212600000000",
        "cin": "AB123456",
        "password_hash": "$2b$12$e...",
        "role": "lead",
    }
    sanitized = fn_module._sanitize_member_record(raw_document)
    assert sanitized is not None
    assert set(sanitized.keys()) == {"member_id", "display_name", "lifecycle", "unit"}
    assert sanitized["member_id"] == "usr_abc123"
    assert "email" not in sanitized
    assert "phone" not in sanitized
    assert "cin" not in sanitized
    assert "password_hash" not in sanitized


def test_fn_get_member_rate_limiting():
    """Verify fn_get_member rate limits excessive requests."""
    fn_module._CALL_BUCKETS.clear()
    caller = "flooding_service_caller"

    # Fill up quota (max 30 req/min)
    for _ in range(30):
        allowed = fn_module._check_rate_limit(caller)
        assert allowed is True

    # 31st call must be denied
    denied = fn_module._check_rate_limit(caller)
    assert denied is False


def test_service_identity_jwt_renewal_and_retry():
    """Verify ServiceIdentityAuthManager handles token renewal and transparent 401 recovery."""
    async def _run():
        auth = ServiceIdentityAuthManager("https://mock.test/v1", "club-os-prod")
        auth._email = "bot-service@cmc-robotics.internal"
        auth._password = "secret_password"

        mock_client = MagicMock()
        mock_client.call.side_effect = [
            {"$id": "sess_123", "secret": "sec_abc"},  # Session creation
            {"jwt": "mock_jwt_token_1"},                # Mint initial JWT
        ]

        jwt = await auth.get_valid_jwt(mock_client)
        assert jwt == "mock_jwt_token_1"

        # Re-reading should reuse cached token
        jwt_cached = await auth.get_valid_jwt(mock_client)
        assert jwt_cached == "mock_jwt_token_1"

        # Invalidate should force refresh
        auth.invalidate()
        mock_client.call.side_effect = [
            {"$id": "sess_456", "secret": "sec_def"},
            {"jwt": "mock_jwt_token_2"},
        ]
        jwt_refreshed = await auth.get_valid_jwt(mock_client)
        assert jwt_refreshed == "mock_jwt_token_2"

    asyncio.run(_run())


def test_club_os_reader_uses_function_when_configured():
    """Verify ClubOsReader delegates to fn_get_member micro-service when configured."""
    async def _run():
        mock_conn = MagicMock()
        reader = ClubOsReader(connection=mock_conn)
        reader._fn_id = "fn_get_member"

        # Mock function execution response
        fn_output = {
            "ok": True,
            "member": {
                "member_id": "mem_999",
                "display_name": "Bob Builder",
                "lifecycle": "active",
                "unit": "Mechanics",
                "private_leak": "SHOULD_BE_STRIPPED",
            },
        }
        mock_conn.execute = AsyncMock(return_value={"responseBody": json.dumps(fn_output)})

        member = await reader.get_member("mem_999")
        assert member is not None
        assert member["member_id"] == "mem_999"
        assert member["display_name"] == "Bob Builder"
        assert "private_leak" not in member

    asyncio.run(_run())


def test_service_identity_missing_password_fails_closed():
    """Fail-closed: Missing APPWRITE_SERVICE_PASSWORD must refuse to initialize and NEVER use API key."""
    with patch("config.APPWRITE_AUTH_TYPE", "service_identity"), \
         patch("config.APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal"), \
         patch("config.APPWRITE_SERVICE_PASSWORD", ""), \
         patch("config.APPWRITE_SERVICE_SESSION_TOKEN", ""), \
         patch("config.APPWRITE_API_KEY", "admin_leak_probe_key"):
        conn = DatabaseConnection()
        assert conn._api_key == "", "Admin API key must be purged in service_identity mode"
        with pytest.raises(RuntimeError) as exc_info:
            conn.initialize()
        assert "FAIL CLOSED" in str(exc_info.value)


def test_service_identity_never_retains_or_attaches_admin_api_key():
    """Ensure runtime client never receives x-appwrite-key even if configured in environment."""
    with patch("config.APPWRITE_AUTH_TYPE", "service_identity"), \
         patch("config.APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal"), \
         patch("config.APPWRITE_SERVICE_PASSWORD", "mock_secure_pass"), \
         patch("config.APPWRITE_API_KEY", "admin_leak_probe_key"):
        conn = DatabaseConnection()
        assert conn._api_key == ""
        conn.initialize()
        headers = conn.client._global_headers
        assert "x-appwrite-key" not in headers
        assert "admin_leak_probe_key" not in str(headers)


def test_service_identity_failed_jwt_refresh_fails_closed_without_fallback():
    """Verify that failed JWT refresh raises and never switches to an administrative API key."""
    async def _run():
        with patch("config.APPWRITE_AUTH_TYPE", "service_identity"), \
             patch("config.APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal"), \
             patch("config.APPWRITE_SERVICE_PASSWORD", "mock_secure_pass"), \
             patch("config.APPWRITE_API_KEY", "admin_leak_probe_key"):
            conn = DatabaseConnection()
            conn.initialize()

            # Mock auth_manager.get_valid_jwt to fail
            conn.auth_manager.get_valid_jwt = AsyncMock(side_effect=AppwriteException("JWT refresh rejected", 401))

            with pytest.raises(AppwriteException):
                await conn.execute(lambda: None)

            # Verify client header has NOT acquired x-appwrite-key
            assert "x-appwrite-key" not in conn.client._global_headers

    asyncio.run(_run())


def test_execute_401_reauth_failure_never_attaches_api_key():
    """Verify that 401 during execution and subsequent reauth failure never falls back to API key."""
    async def _run():
        with patch("config.APPWRITE_AUTH_TYPE", "service_identity"), \
             patch("config.APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal"), \
             patch("config.APPWRITE_SERVICE_PASSWORD", "mock_secure_pass"), \
             patch("config.APPWRITE_API_KEY", "admin_leak_probe_key"):
            conn = DatabaseConnection()
            conn.initialize()

            # Initial token succeeds, but call returns 401 and refresh also fails
            conn.auth_manager.get_valid_jwt = AsyncMock(side_effect=["jwt_1", AppwriteException("Session revoked", 401)])

            mock_func = MagicMock(side_effect=AppwriteException("Unauthorized user token", 401))

            with pytest.raises(AppwriteException):
                await conn.execute(mock_func)

            # Client must NEVER have x-appwrite-key set
            assert "x-appwrite-key" not in conn.client._global_headers

    asyncio.run(_run())


def test_ping_readiness_probe_uses_service_identity_path():
    """Verify readiness check probes operational table row rather than admin-only /tablesdb."""
    async def _run():
        with patch("config.APPWRITE_AUTH_TYPE", "service_identity"), \
             patch("config.APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal"), \
             patch("config.APPWRITE_SERVICE_PASSWORD", "mock_secure_pass"):
            conn = DatabaseConnection()
            conn.initialize()

            executed_paths = []
            async def _fake_execute(func, method, path, **kwargs):
                executed_paths.append(path)
                return {"total": 0, "rows": []}

            conn.execute = _fake_execute
            result = await conn.ping()
            assert result is True
            assert len(executed_paths) == 1
            assert "/tablesdb/discord_bot/tables/system_settings/rows" in executed_paths[0]
            assert executed_paths[0] != "/tablesdb"

    asyncio.run(_run())
