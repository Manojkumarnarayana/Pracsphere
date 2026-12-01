"""The API's database role is subject to RLS: the database itself hides other organizations' rows.

Runs only when ``PRACWORKOS_TEST_DATABASE_URL`` (the application connection, i.e. the
``pracworkos_runtime`` role) and ``PRACWORKOS_TEST_ADMIN_DATABASE_URL`` (the owner of the same
throwaway database) are both set; see ``app/shared/testing.py``.

It goes through the application's own session factory (``PlatformResources`` with the
``after_begin`` tenant listener) and deliberately issues queries WITHOUT any application-level
``organization_id`` predicate, so only PostgreSQL row-level security stands between the
organizations.
"""

from __future__ import annotations

import os
from uuid import uuid4

import asyncpg
import pytest
import pytest_asyncio
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from app.core.config import PlatformSettings
from app.core.request_context import bind_tenant_context, reset_tenant_context
from app.core.resources import PlatformResources
from app.modules.office_core.models import Client as OfficeClient
from app.shared.testing import admin_test_url, app_test_url

pytestmark = [
    pytest.mark.skipif(
        not (os.getenv("PRACWORKOS_TEST_DATABASE_URL") and os.getenv("PRACWORKOS_TEST_ADMIN_DATABASE_URL")),
        reason="needs PRACWORKOS_TEST_DATABASE_URL (runtime role) and PRACWORKOS_TEST_ADMIN_DATABASE_URL (owner)",
    ),
    pytest.mark.asyncio,
]


def _plain(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://").replace("postgresql+psycopg://", "postgresql://")


@pytest_asyncio.fixture
async def two_orgs():
    ids = {k: uuid4() for k in ("org_a", "org_b", "user_a", "user_b", "ws_a", "ws_b", "client_a", "client_b")}
    admin = await asyncpg.connect(_plain(admin_test_url()))
    try:
        for user in ("user_a", "user_b"):
            await admin.execute(
                "INSERT INTO users (id, email, email_normalized, display_name, status, version) "
                "VALUES ($1, $2, $2, $3, 'ACTIVE', 1)",
                ids[user], f"{ids[user]}@example.test", user,
            )
        for org, user, ws, client in (("org_a", "user_a", "ws_a", "client_a"), ("org_b", "user_b", "ws_b", "client_b")):
            await admin.execute(
                "INSERT INTO organizations (id, slug, name, kind, status, created_by_user_id, version) "
                "VALUES ($1, $2, $3, 'TEAM', 'ACTIVE', $4, 1)",
                ids[org], f"rls-{ids[org].hex[:12]}", f"RLS {org}", ids[user],
            )
            await admin.execute(
                "INSERT INTO workspaces (id, organization_id, name, slug, workspace_type, status, owner_user_id, version) "
                "VALUES ($1, $2, 'Office', $3, 'OFFICE', 'ACTIVE', $4, 1)",
                ids[ws], ids[org], f"rls-{ids[ws].hex[:12]}", ids[user],
            )
            await admin.execute(
                "INSERT INTO office_clients (id, organization_id, workspace_id, reference_code, name, status, "
                "created_by_user_id, version) VALUES ($1, $2, $3, $4, $5, 'ACTIVE', $6, 1)",
                ids[client], ids[org], ids[ws], f"RLS-{ids[client].hex[:6]}", f"Client of {org}", ids[user],
            )
        yield ids
    finally:
        await admin.execute("DELETE FROM office_clients WHERE id = ANY($1::uuid[])", [ids["client_a"], ids["client_b"]])
        await admin.execute("DELETE FROM workspaces WHERE id = ANY($1::uuid[])", [ids["ws_a"], ids["ws_b"]])
        await admin.execute("DELETE FROM organizations WHERE id = ANY($1::uuid[])", [ids["org_a"], ids["org_b"]])
        await admin.execute("DELETE FROM users WHERE id = ANY($1::uuid[])", [ids["user_a"], ids["user_b"]])
        await admin.close()


@pytest_asyncio.fixture
async def resources():
    res = PlatformResources(PlatformSettings(database_url=app_test_url()))
    try:
        yield res
    finally:
        await res.close()


async def test_application_role_is_not_superuser_and_cannot_bypass_rls(resources) -> None:
    async with resources.engine.connect() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT rolsuper, rolbypassrls, pg_has_role(current_user, 'pracworkos_app', 'MEMBER') AS is_app "
                    "FROM pg_roles WHERE rolname = current_user"
                )
            )
        ).mappings().one()
    assert row["rolsuper"] is False, "the API must not connect as a superuser (RLS would be skipped)"
    assert row["rolbypassrls"] is False, "the API role must not have BYPASSRLS"
    assert row["is_app"] is True


async def test_rls_blocks_other_organization_without_any_app_filter(two_orgs, resources) -> None:
    ids = two_orgs
    mine = [ids["client_a"], ids["client_b"]]

    # Tenant context bound to org A (as get_current_principal does); queries carry NO org predicate.
    tokens = bind_tenant_context(organization_id=ids["org_a"], principal_id=ids["user_a"])
    try:
        async with resources.session_factory() as session:
            orm_rows = (await session.execute(select(OfficeClient).where(OfficeClient.id.in_(mine)))).scalars().all()
            assert [r.id for r in orm_rows] == [ids["client_a"]]

            raw = (
                await session.execute(
                    text("SELECT id, organization_id FROM office_clients WHERE id = ANY(:ids)"), {"ids": mine}
                )
            ).all()
            assert [(r.id, r.organization_id) for r in raw] == [(ids["client_a"], ids["org_a"])]

            # Even a direct lookup by primary key, or by org B's workspace, returns nothing.
            assert await session.get(OfficeClient, ids["client_b"]) is None
            count_b = await session.scalar(
                select(func.count()).select_from(OfficeClient).where(OfficeClient.workspace_id == ids["ws_b"])
            )
            assert count_b == 0

            # Updates and deletes cannot reach org B's row either.
            updated = await session.execute(
                text("UPDATE office_clients SET name = 'hijacked' WHERE id = :id"), {"id": ids["client_b"]}
            )
            assert updated.rowcount == 0
            deleted = await session.execute(text("DELETE FROM office_clients WHERE id = :id"), {"id": ids["client_b"]})
            assert deleted.rowcount == 0
            await session.rollback()

        # WITH CHECK: inserting a row for org B while bound to org A is rejected by PostgreSQL.
        async with resources.session_factory() as session:
            with pytest.raises((ProgrammingError, DBAPIError)) as excinfo:
                await session.execute(
                    text(
                        "INSERT INTO office_clients (id, organization_id, workspace_id, reference_code, name, status, "
                        "created_by_user_id, version) VALUES (:id, :org, :ws, 'X-1', 'Cross tenant', 'ACTIVE', :u, 1)"
                    ),
                    {"id": uuid4(), "org": ids["org_b"], "ws": ids["ws_b"], "u": ids["user_b"]},
                )
            assert "row-level security" in str(excinfo.value)
            await session.rollback()
    finally:
        reset_tenant_context(tokens)

    # No tenant context at all (e.g. a forgotten worker scope): nothing is visible, fail closed.
    async with resources.session_factory() as session:
        none = (await session.execute(select(OfficeClient.id).where(OfficeClient.id.in_(mine)))).scalars().all()
        assert none == []

    # The owner connection still sees both rows: the data is there, RLS is what hid it.
    admin = await asyncpg.connect(_plain(admin_test_url()))
    try:
        assert await admin.fetchval("SELECT count(*) FROM office_clients WHERE id = ANY($1::uuid[])", mine) == 2
    finally:
        await admin.close()


async def test_audit_events_are_append_only_for_the_application_role(two_orgs, resources) -> None:
    ids = two_orgs
    tokens = bind_tenant_context(organization_id=ids["org_a"], principal_id=ids["user_a"])
    try:
        async with resources.session_factory() as session:
            with pytest.raises((ProgrammingError, DBAPIError)) as excinfo:
                await session.execute(text("DELETE FROM security_audit_events WHERE false"))
            assert "permission denied" in str(excinfo.value)
            await session.rollback()
    finally:
        reset_tenant_context(tokens)
