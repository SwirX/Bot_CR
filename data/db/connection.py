"""Appwrite TablesDB connection manager with non-blocking async execution.

Addresses the Appwrite 1.9.6 server vs SDK 24.0.0 header and model discrepancies
by ensuring proper x-appwrite-project headers and clean dictionary serialization.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, TypeVar

from appwrite.client import Client
from appwrite.exception import AppwriteException
from appwrite.services.tables_db import TablesDB

import config
from data.db.auth_manager import ServiceIdentityAuthManager

LOG = logging.getLogger("bot.db.connection")
ReturnType = TypeVar("ReturnType")


class DatabaseConnection:
    """Manages Appwrite client instances and thread-safe async execution."""

    def __init__(self) -> None:
        self._endpoint = getattr(config, "APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1")
        self._project_id = getattr(config, "APPWRITE_PROJECT_ID", "club-os-prod")
        self.auth_type = getattr(config, "APPWRITE_AUTH_TYPE", "api_key").lower().strip()

        # Enforce fail-closed zero retention of administrative write API key in service_identity mode
        if self.auth_type == "service_identity":
            self._api_key = ""
        else:
            self._api_key = getattr(config, "APPWRITE_API_KEY", "")

        self._database_id = getattr(config, "APPWRITE_DATABASE_ID", "discord_bot")
        self._club_os_db_id = getattr(config, "CLUB_OS_DATABASE_ID", "club_os")

        self.auth_manager = ServiceIdentityAuthManager(self._endpoint, self._project_id)
        self._client: Client | None = None
        self._tables_db: TablesDB | None = None

    def initialize(self) -> None:
        if self.auth_type == "service_identity":
            service_pass = getattr(config, "APPWRITE_SERVICE_PASSWORD", "")
            service_token = getattr(config, "APPWRITE_SERVICE_SESSION_TOKEN", "")
            if not service_pass and not service_token:
                raise RuntimeError(
                    "FAIL CLOSED: APPWRITE_AUTH_TYPE is 'service_identity' but APPWRITE_SERVICE_PASSWORD is empty. "
                    "Production runtime refuses to boot without dedicated service identity credentials. "
                    "Falling back to administrative API key is strictly prohibited."
                )

        client = (
            Client()
            .set_endpoint(self._endpoint)
            .set_project(self._project_id)
            .add_header("x-appwrite-project", self._project_id)
            .add_header("content-type", "application/json")
        )
        # Administrative API key is NEVER set in service_identity mode
        if self.auth_type != "service_identity" and not self.auth_manager.is_service_identity_configured and self._api_key:
            client.set_key(self._api_key)

        self._client = client
        self._tables_db = TablesDB(self._client)

    @property
    def client(self) -> Client:
        if self._client is None:
            self.initialize()
        assert self._client is not None
        return self._client

    @property
    def tables_db(self) -> TablesDB:
        if self._tables_db is None:
            self.initialize()
        assert self._tables_db is not None
        return self._tables_db

    @property
    def database_id(self) -> str:
        return self._database_id

    @property
    def club_os_database_id(self) -> str:
        return self._club_os_db_id

    def _assert_writable_database(self, database_id: str) -> None:
        if database_id == self._club_os_db_id or database_id.strip().lower() == "club_os":
            raise PermissionError(
                "CRITICAL SECURITY VIOLATION: Database 'club_os' is strictly READ-ONLY. "
                "Mutations against club_os are blocked by Bot_CR security invariants."
            )

    async def execute(self, func: Callable[..., ReturnType], *args: Any, **kwargs: Any) -> ReturnType:
        """Execute Appwrite calls with JWT token management and exponential backoff."""
        if self.auth_type == "service_identity":
            # Invariant: Project-wide administrative key is strictly purged from client
            self.client._global_headers.pop("x-appwrite-key", None)

        if self.auth_manager.is_service_identity_configured:
            jwt = await self.auth_manager.get_valid_jwt(self.client)
            self.client.add_header("x-appwrite-jwt", jwt)

        max_retries = 3
        delay = 0.5
        for attempt in range(max_retries):
            try:
                return await asyncio.to_thread(func, *args, **kwargs)
            except AppwriteException as exc:
                if exc.code == 401 and self.auth_manager.is_service_identity_configured and attempt == 0:
                    LOG.warning("Received 401 with service JWT; invalidating token and re-authenticating...")
                    self.auth_manager.invalidate()
                    fresh_jwt = await self.auth_manager.get_valid_jwt(self.client)
                    self.client.add_header("x-appwrite-jwt", fresh_jwt)
                    continue

                if exc.code in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
                    wait_time = delay * (2 ** attempt)
                    LOG.warning(
                        "Transient Appwrite error (%s), retrying in %.2fs (attempt %d/%d)",
                        exc.code,
                        wait_time,
                        attempt + 1,
                        max_retries,
                    )
                    await asyncio.sleep(wait_time)
                    continue
                raise
            except Exception as exc:
                if attempt < max_retries - 1 and any(
                    sig in str(exc).lower() for sig in ("connection", "timeout", "reset by peer")
                ):
                    wait_time = delay * (2 ** attempt)
                    LOG.warning(
                        "Transient network error, retrying in %.2fs (attempt %d/%d): %s",
                        wait_time,
                        attempt + 1,
                        max_retries,
                        exc,
                    )
                    await asyncio.sleep(wait_time)
                    continue
                raise
        return await asyncio.to_thread(func, *args, **kwargs)

    async def get_row(self, table_id: str, row_id: str, database_id: str | None = None) -> dict[str, Any] | None:
        db = database_id or self._database_id
        path = f"/tablesdb/{db}/tables/{table_id}/rows/{row_id}"
        try:
            return await self.execute(self.client.call, "get", path)
        except AppwriteException as exc:
            if exc.code == 404:
                return None
            raise

    async def list_rows(
        self,
        table_id: str,
        queries: list[str] | None = None,
        database_id: str | None = None,
    ) -> list[dict[str, Any]]:
        db = database_id or self._database_id
        path = f"/tablesdb/{db}/tables/{table_id}/rows"
        params = {}
        if queries:
            params["queries"] = queries
        res = await self.execute(self.client.call, "get", path, params=params)
        return res.get("rows", [])

    async def create_row(self, table_id: str, row_id: str, data: dict[str, Any], database_id: str | None = None) -> dict[str, Any]:
        db = database_id or self._database_id
        self._assert_writable_database(db)
        return await self.execute(self.client.call, "post", f"/tablesdb/{db}/tables/{table_id}/rows", params={"rowId": row_id, "data": data})

    async def update_row(self, table_id: str, row_id: str, data: dict[str, Any], database_id: str | None = None) -> dict[str, Any]:
        db = database_id or self._database_id
        self._assert_writable_database(db)
        return await self.execute(self.client.call, "patch", f"/tablesdb/{db}/tables/{table_id}/rows/{row_id}", params={"data": data})

    async def upsert_row(self, table_id: str, row_id: str, data: dict[str, Any], database_id: str | None = None) -> dict[str, Any]:
        db = database_id or self._database_id
        self._assert_writable_database(db)
        try:
            return await self.create_row(table_id, row_id, data, database_id=db)
        except AppwriteException as exc:
            if exc.code == 409:
                return await self.update_row(table_id, row_id, data, database_id=db)
            raise

    async def delete_row(self, table_id: str, row_id: str, database_id: str | None = None) -> bool:
        db = database_id or self._database_id
        self._assert_writable_database(db)
        await self.execute(self.client.call, "delete", f"/tablesdb/{db}/tables/{table_id}/rows/{row_id}")
        return True

    async def ping(self) -> bool:
        """Service identity readiness probe: verifies access to operational store without admin privileges."""
        from appwrite.query import Query

        try:
            path = f"/tablesdb/{self._database_id}/tables/system_settings/rows"
            res = await self.execute(self.client.call, "get", path, params={"queries": [Query.limit(1)]})
            return isinstance(res, dict) and "rows" in res
        except Exception as exc:
            LOG.error("Appwrite service identity ping failed: %s", exc)
            return False


db_connection = DatabaseConnection()
