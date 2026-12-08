"""Appwrite Function: fn_get_member (Read-Only Member Lookup Micro-Service).

Enforces strictly approved member lookups against club_os with least-privilege
read scopes, anti-enumeration protections, caller authentication, and zero write surface.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any

from appwrite.client import Client
from appwrite.query import Query

ALLOWED_ACTIONS = {"get_member_by_id", "lookup_member_by_name"}
APPROVED_OUTPUT_FIELDS = {"member_id", "display_name", "lifecycle", "unit"}

_CALL_BUCKETS: dict[str, list[float]] = {}
RATE_LIMIT_WINDOW = 60.0
MAX_CALLS_PER_WINDOW = 30  # Tightened from 60 to prevent scraping


def _check_rate_limit(caller_id: str) -> bool:
    now = time.monotonic()
    calls = _CALL_BUCKETS.setdefault(caller_id, [])
    calls[:] = [t for t in calls if now - t < RATE_LIMIT_WINDOW]
    if len(calls) >= MAX_CALLS_PER_WINDOW:
        return False
    calls.append(now)
    return True


def _sanitize_member_record(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if not raw:
        return None
    mid = raw.get("member_id") or raw.get("$id") or raw.get("id") or ""
    return {
        "member_id": str(mid),
        "display_name": str(raw.get("display_name", "")),
        "lifecycle": str(raw.get("lifecycle", "active")),
        "unit": str(raw.get("unit", raw.get("cell", ""))),
    }


def main(context: Any) -> Any:
    # Strictly require authenticated Appwrite user identity; deny anonymous calls
    caller = str(context.req.headers.get("x-appwrite-user-id") or "").strip()
    if not caller:
        return context.res.json(
            {"ok": False, "error": "Anonymous invocation is strictly forbidden. Authentication required."},
            status=401,
        )

    # Enforce caller restriction if configured
    allowed_caller = os.getenv("ALLOWED_CALLER_USER_ID", "").strip()
    if allowed_caller and caller != allowed_caller:
        return context.res.json({"ok": False, "error": "Unauthorized caller identity"}, status=403)

    if not _check_rate_limit(caller):
        return context.res.json({"ok": False, "error": "Rate limit exceeded (max 30 req/min)"}, status=429)

    raw_body = context.req.body
    if isinstance(raw_body, str):
        try:
            body = json.loads(raw_body)
        except Exception:
            return context.res.json({"ok": False, "error": "Invalid JSON body"}, status=400)
    elif isinstance(raw_body, dict):
        body = raw_body
    else:
        body = {}

    # Verify optional shared invocation secret against direct URL abuse
    expected_secret = os.getenv("FUNCTION_INVOCATION_SECRET", "").strip()
    if expected_secret:
        caller_secret = str(body.get("secret", "")).strip()
        if caller_secret != expected_secret:
            return context.res.json({"ok": False, "error": "Invalid or missing function invocation secret"}, status=403)

    action = body.get("action", "").strip()
    if action not in ALLOWED_ACTIONS:
        return context.res.json(
            {"ok": False, "error": f"Unauthorized action '{action}'. Only approved read queries are permitted."},
            status=400,
        )

    endpoint = os.getenv("APPWRITE_FUNCTION_ENDPOINT", os.getenv("APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1"))
    project_id = os.getenv("APPWRITE_FUNCTION_PROJECT_ID", os.getenv("APPWRITE_PROJECT_ID", "club-os-prod"))
    # Prefer automatically injected ephemeral execution key with configured scopes
    api_key = os.getenv("APPWRITE_FUNCTION_API_KEY", os.getenv("APPWRITE_API_KEY", ""))
    database_id = os.getenv("CLUB_OS_DATABASE_ID", "club_os")

    client = (
        Client()
        .set_endpoint(endpoint)
        .set_project(project_id)
        .add_header("x-appwrite-project", project_id)
        .add_header("content-type", "application/json")
    )
    if api_key:
        client.set_key(api_key)

    if action == "get_member_by_id":
        member_id = str(body.get("member_id", "")).strip()
        if not member_id or not re.match(r"^[a-zA-Z0-9_\-\.]{1,36}$", member_id):
            return context.res.json({"ok": False, "error": "Invalid member_id format"}, status=400)

        path = f"/tablesdb/{database_id}/tables/members/rows/{member_id}"
        try:
            res = client.call("get", path)
            clean = _sanitize_member_record(res)
            return context.res.json({"ok": True, "member": clean})
        except Exception as exc:
            context.log(f"Member lookup 404/error: {exc}")
            return context.res.json({"ok": True, "member": None})

    elif action == "lookup_member_by_name":
        query = str(body.get("query", "")).strip()
        # Require at least 3 chars to prevent single-character broad enumeration
        if not query or len(query) < 3 or len(query) > 50:
            return context.res.json({"ok": False, "error": "Query length must be between 3 and 50 characters"}, status=400)

        clean_query = re.sub(r"[^\w\s\-]", "", query)
        path = f"/tablesdb/{database_id}/tables/members/rows"
        try:
            # Filter the complete membership dataset at the database engine level
            queries = [Query.contains("display_name", clean_query), Query.limit(10)]
            res = client.call("get", path, params={"queries": queries})
            rows = res.get("rows", [])
            matches = []
            for r in rows:
                clean = _sanitize_member_record(r)
                if clean:
                    matches.append(clean)
                    if len(matches) >= 3:  # Hard cap at 3 to prevent bulk scraping
                        break
            return context.res.json({"ok": True, "members": matches})
        except Exception as exc:
            context.error(f"Search failure: {exc}")
            return context.res.json({"ok": False, "error": "Search failed"}, status=500)

    return context.res.json({"ok": False, "error": "Unknown error"}, status=500)
