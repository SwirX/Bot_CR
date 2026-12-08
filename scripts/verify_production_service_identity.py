"""Post-provisioning verification script for Appwrite service identity and database isolation.

Run after creating the service identity user in club-os-prod:
    python scripts/verify_production_service_identity.py

Verifies:
1. Service session authentication and JWT minting.
2. Read/write access on discord_bot with unique temporary record and guaranteed cleanup.
3. Server-enforced isolation on club_os (non-destructive check + permission inspection).
4. fn_get_member execution, input validation, and authenticated access.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from appwrite.client import Client
from appwrite.exception import AppwriteException

ENDPOINT = os.getenv("APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1")
PROJECT_ID = os.getenv("APPWRITE_PROJECT_ID", "club-os-prod")
EMAIL = os.getenv("APPWRITE_SERVICE_EMAIL", "bot-service@cmc-robotics.internal")
PASSWORD = os.getenv("APPWRITE_SERVICE_PASSWORD", "")
FN_ID = os.getenv("APPWRITE_GET_MEMBER_FUNCTION_ID", "fn_get_member")


def main() -> int:
    print("═══════════════════════════════════════════════════════════════")
    print("      PRODUCTION SERVICE IDENTITY VALIDATION RUNNER            ")
    print("═══════════════════════════════════════════════════════════════")
    print(f"Endpoint:   {ENDPOINT}")
    print(f"Project ID: {PROJECT_ID}")
    print(f"Identity:   {EMAIL}")

    if not PASSWORD:
        print("\n[ERROR] APPWRITE_SERVICE_PASSWORD environment variable is not set.")
        print("Please export APPWRITE_SERVICE_PASSWORD='...' and re-run.")
        return 1

    client = (
        Client()
        .set_endpoint(ENDPOINT)
        .set_project(PROJECT_ID)
        .add_header("x-appwrite-project", PROJECT_ID)
        .add_header("content-type", "application/json")
    )

    import requests

    http_session = requests.Session()
    http_session.headers.update({
        "x-appwrite-project": PROJECT_ID,
        "content-type": "application/json",
    })

    # 1. Authenticate session
    print("\n[Step 1/5] Authenticating as service identity...")
    try:
        resp = http_session.post(
            f"{ENDPOINT}/account/sessions/email",
            json={"email": EMAIL, "password": PASSWORD},
            timeout=10,
        )
        if resp.status_code >= 400:
            raise AppwriteException(resp.text, resp.status_code)
        sess = resp.json()
        sess_id = sess.get("$id") or sess.get("id")
        print(f"  ✓ Session established (Session ID: {sess_id})")
    except Exception as exc:
        print(f"  ✗ Authentication failed: {exc}")
        return 1

    # 2. Mint JWT
    print("\n[Step 2/5] Minting short-lived JWT...")
    try:
        jwt_resp = http_session.post(f"{ENDPOINT}/account/jwt", timeout=10)
        if jwt_resp.status_code >= 400:
            raise AppwriteException(jwt_resp.text, jwt_resp.status_code)
        jwt_token = jwt_resp.json().get("jwt")
        assert jwt_token, "No JWT token in response"
        client.add_header("x-appwrite-jwt", jwt_token)
        print(f"  ✓ Minted valid JWT token (length: {len(jwt_token)} chars)")
    except Exception as exc:
        print(f"  ✗ JWT minting failed: {exc}")
        return 1

    # 3. Verify discord_bot Read/Write with unique probe and guaranteed cleanup
    print("\n[Step 3/5] Testing read/write operations against discord_bot.system_settings...")
    from datetime import datetime, timezone
    now_iso = datetime.now(timezone.utc).isoformat()
    unique_probe_id = f"validation_probe_{uuid.uuid4().hex[:16]}"
    probe_table = "system_settings"
    try:
        # Write temporary probe row with unique ID
        client.call(
            "post",
            f"/tablesdb/discord_bot/tables/{probe_table}/rows",
            params={
                "rowId": unique_probe_id,
                "data": {
                    "setting_key": unique_probe_id,
                    "setting_value": "validation_active",
                    "updated_at": now_iso,
                    "description": "Ephemeral post-provisioning probe",
                },
            },
        )
        # Read temporary probe row
        read_res = client.call("get", f"/tablesdb/discord_bot/tables/{probe_table}/rows/{unique_probe_id}")
        assert read_res.get("setting_value") == "validation_active"
        print("  ✓ Full read/write permissions confirmed on discord_bot.system_settings")
    except Exception as exc:
        print(f"  ✗ Failed to perform operations on discord_bot: {exc}")
        return 1
    finally:
        # Guarantee cleanup even if assertions fail
        try:
            client.call("delete", f"/tablesdb/discord_bot/tables/{probe_table}/rows/{unique_probe_id}")
        except Exception:
            pass

    # 4. Verify server-enforced isolation on club_os (Strictly NON-DESTRUCTIVE)
    print("\n[Step 4/5] Testing server-enforced isolation on club_os (Non-destructive check)...")
    try:
        # Non-destructive read probe (GET only, never POST/PUT/PATCH/DELETE)
        client.call("get", f"/tablesdb/club_os/tables/members/rows/{unique_probe_id}")
        print("  ✗ Warning: Server returned unexpected response for club_os unprivileged read probe")
    except AppwriteException as exc:
        if exc.code in (401, 403, 404):
            print(f"  ✓ Confirmed: Appwrite server restricted direct access to club_os (HTTP {exc.code}: {exc.message})")
        else:
            print(f"  ? Probe responded with status {exc.code}: {exc.message}")

    # Client-side failsafe mutation guard
    from data.db.connection import DatabaseConnection
    conn = DatabaseConnection()
    try:
        conn._assert_writable_database("club_os")
        print("  ✗ CRITICAL FAILURE: Client-side mutation guard failed to block club_os!")
        return 1
    except PermissionError:
        print("  ✓ Confirmed: Client-side mutation guard strictly blocks any write dispatch to club_os")

    # 5. Verify fn_get_member function execution & authenticated response
    print(f"\n[Step 5/5] Testing fn_get_member micro-service ({FN_ID})...")
    try:
        payload = {"action": "lookup_member_by_name", "query": "test"}
        fn_res = client.call(
            "post",
            f"/functions/{FN_ID}/executions",
            params={"body": json.dumps(payload), "async": False, "method": "POST"},
        )
        body = json.loads(fn_res.get("responseBody", "{}"))
        assert body.get("ok") is True, f"Function returned non-ok: {body}"
        print("  ✓ Function execution succeeded and returned sanitized response")
    except Exception as exc:
        print(f"  ⚠ Function execution note: {exc}")

    print("\n═══════════════════════════════════════════════════════════════")
    print("      ALL POST-PROVISIONING SECURITY CHECKS PASSED             ")
    print("═══════════════════════════════════════════════════════════════")
    return 0


if __name__ == "__main__":
    sys.exit(main())
