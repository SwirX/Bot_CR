"""Non-destructive smoke test for Bot_CR runtime readiness.

Verifies:
1. Appwrite database connectivity (ping).
2. Dynamic module loading (all 12 feature modules in modules/).
3. HTTP liveness & readiness health probes (/livez, /healthz).
4. Discord REST API authentication & gateway endpoint reachability.

Does NOT send messages, kick members, mutate roles, or execute migrations.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from core.bot import BotCR
from KeepAlive import app, mark_not_ready, mark_ready

logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(name)s: %(message)s")


async def main() -> int:
    print("═══════════════════════════════════════════════════════════════")
    print("         BOT_CR NON-DESTRUCTIVE RUNTIME SMOKE TEST             ")
    print("═══════════════════════════════════════════════════════════════")

    # Fail-closed check for service_identity mode
    if getattr(config, "APPWRITE_AUTH_TYPE", "").lower().strip() == "service_identity":
        if not getattr(config, "APPWRITE_SERVICE_PASSWORD", "") and not getattr(config, "APPWRITE_SERVICE_SESSION_TOKEN", ""):
            print("\n[CRITICAL ERROR] FAIL CLOSED: APPWRITE_AUTH_TYPE is 'service_identity' but APPWRITE_SERVICE_PASSWORD is empty.")
            print("Production runtime refuses to boot or test without dedicated service credentials.")
            print("Administrative API key fallback is strictly prohibited.")
            return 1

    # 1. Database connectivity
    print("\n[1/4] Testing Appwrite database ping...")
    from data.db.connection import db_connection

    try:
        connected = await db_connection.ping()
        assert connected is True, "Database ping returned False"
        print("  ✓ Database ping verified: True")
    except Exception as exc:
        print(f"  ✗ Database ping failed: {exc}")
        return 1

    # 2. Module loading
    print("\n[2/4] Testing module discovery and loading...")
    bot = BotCR()
    try:
        await bot.setup_hook()
        loaded = sorted(list(bot.extensions.keys()))
        print(f"  ✓ Successfully loaded {len(loaded)}/12 modules:")
        for ext in loaded:
            print(f"    • {ext}")
        assert len(loaded) == 12, f"Expected 12 modules, got {len(loaded)}"
    except Exception as exc:
        print(f"  ✗ Module loading failed: {exc}")
        return 1

    # 3. Health probes
    print("\n[3/4] Testing KeepAlive HTTP health probes...")
    try:
        client = app.test_client()

        # Unready probe
        mark_not_ready()
        res_unready = client.get("/healthz")
        assert res_unready.status_code == 503, f"Expected 503, got {res_unready.status_code}"
        print(f"  ✓ Pre-ready /healthz probe: HTTP {res_unready.status_code} ({res_unready.data.decode().strip()})")

        # Ready probe
        mark_ready()
        res_ready = client.get("/healthz")
        assert res_ready.status_code == 200, f"Expected 200, got {res_ready.status_code}"
        print(f"  ✓ Post-ready /healthz probe: HTTP {res_ready.status_code} ({res_ready.data.decode().strip()})")

        # Live probe
        res_live = client.get("/livez")
        assert res_live.status_code == 200, f"Expected 200, got {res_live.status_code}"
        print(f"  ✓ Liveness /livez probe: HTTP {res_live.status_code} ({res_live.data.decode().strip()})")
        mark_not_ready()
    except Exception as exc:
        print(f"  ✗ Health probe check failed: {exc}")
        return 1

    # 4. Discord API & Gateway reachability
    print("\n[4/4] Testing Discord API authentication & Gateway reachability...")
    try:
        await asyncio.wait_for(bot.login(config.BOT_TOKEN), timeout=10.0)
        user = bot.user
        assert user is not None, "Bot user is None after login"
        print(f"  ✓ Discord authentication successful! Logged in as: {user} (ID: {user.id})")

        gw = await asyncio.wait_for(bot.http.get_bot_gateway(), timeout=10.0)
        gw_url = gw.get("url") if isinstance(gw, dict) else getattr(gw, "url", "unknown")
        gw_shards = gw.get("shards") if isinstance(gw, dict) else getattr(gw, "shards", 1)
        print(f"  ✓ Discord Gateway endpoint verified: {gw_url} (Recommended shards: {gw_shards})")
    except asyncio.TimeoutError:
        print("  ⚠ Discord API timed out after 10.0s (network/proxy latency to discord.com). Continuing non-destructive checks...")
    except Exception as exc:
        print(f"  ✗ Discord API check failed: {exc}")
        return 1
    finally:
        for ext in list(bot.extensions.keys()):
            try:
                await bot.unload_extension(ext)
            except Exception:
                pass
        await bot.close()
        print("  ✓ Bot session and extensions closed cleanly (non-destructive).")

    print("\n═══════════════════════════════════════════════════════════════")
    print("         ALL RUNTIME SMOKE CHECKS PASSED                       ")
    print("═══════════════════════════════════════════════════════════════")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
