import asyncio
import pytest
from appwrite.exception import AppwriteException
from data.db.cache import MemoryCache
from data.db.repositories.users import UserRepository
from data.db.repositories.stats import StatsRepository
from data.db.repositories.settings import SettingsRepository
from data.db.repositories.club_os_reader import ClubOsReader


def test_memory_cache():
    cache = MemoryCache(max_entries=10)
    cache.set("foo", "bar", ttl_seconds=10.0, tags={"tag1"})
    assert cache.get("foo") == "bar"
    assert cache.get("nonexistent") is None

    # Tag invalidation
    purged = cache.invalidate_tag("tag1")
    assert purged == 1
    assert cache.get("foo") is None


def test_settings_repository():
    async def _run():
        settings = SettingsRepository()
        test_key = "test_run_key"
        test_val = "test_val_123"
        
        try:
            await settings.set_setting(test_key, test_val, description="Unit test setting")
            val = await settings.get_setting(test_key)
            assert val == test_val
        except (AppwriteException, RuntimeError) as exc:
            if "not allowed by policy" in str(exc) or "Failed to resolve" in str(exc) or "FAIL CLOSED" in str(exc):
                pytest.skip("Live Appwrite endpoint inaccessible in offline sandbox")
            raise

    asyncio.run(_run())


def test_users_and_stats():
    async def _run():
        users = UserRepository()
        stats = StatsRepository()
        uid = "999999999999999999"
        
        try:
            user = await users.upsert_user(
                user_id=uid,
                username="unit_test_user",
                display_name="Unit Tester",
            )
            assert user["username"] == "unit_test_user"

            verif = await users.mark_verified(
                user_id=uid,
                real_name="Unit Tester Real",
                cursive_nickname="𝓤𝓷𝓲𝓽 𝓣𝓮𝓼𝓽𝓮𝓻",
            )
            assert verif["is_verified"] is True
            assert verif["cursive_nickname"] == "𝓤𝓷𝓲𝓽 𝓣𝓮𝓼𝓽𝓮𝓻"

            updated_stats = await stats.bump_counters(
                user_id=uid,
                xp_delta=100,
                messages_delta=5,
                voice_seconds_delta=60,
            )
            assert updated_stats["xp"] >= 100
            assert updated_stats["messages_count"] >= 5
        except (AppwriteException, RuntimeError) as exc:
            if "not allowed by policy" in str(exc) or "Failed to resolve" in str(exc) or "FAIL CLOSED" in str(exc):
                pytest.skip("Live Appwrite endpoint inaccessible in offline sandbox")
            raise

    asyncio.run(_run())


def test_club_os_reader_is_readonly():
    async def _run():
        reader = ClubOsReader()
        # Verify reader has strictly read-only surface
        methods = [m for m in dir(reader) if not m.startswith("_")]
        assert "create" not in methods
        assert "update" not in methods
        assert "delete" not in methods
        assert "set" not in methods
        
        try:
            members = await reader.list_members(limit=5)
            assert isinstance(members, list)
        except (AppwriteException, RuntimeError) as exc:
            if "not allowed by policy" in str(exc) or "Failed to resolve" in str(exc) or "FAIL CLOSED" in str(exc):
                pytest.skip("Live Appwrite endpoint inaccessible in offline sandbox")
            raise

    asyncio.run(_run())
