"""gap1 P1-05: PracSupport ticket <-> PracWorkOS job link (/api/int/support-links, /api/v1/jobs/{id}/support-links).

Same harness as the P1-02 suite (throwaway PostgreSQL migrated to head, runtime role so RLS applies,
``PRACWORKOS_TEST_DATABASE_URL`` / ``PRACWORKOS_TEST_ADMIN_DATABASE_URL``). The job is created through the P1-02
route; PracSupport is the caller with a per-run key of scope ``support``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import httpx
import pytest
from fastapi import FastAPI, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.dependencies import get_db_session
from app.core.exception_handlers import install_exception_handlers
from app.modules.engagement_link.router import router as engagement_router
from app.modules.identity_access.permissions import Principal, _bind_principal_tenant, get_current_principal
from app.modules.identity_access.repository import IdentityAccessRepository
from app.modules.jobs.router import router as jobs_router
from app.modules.prachub.service_auth import hash_key
from app.modules.support_link.router import router as support_router
from app.modules.support_link.router import staff_router as support_staff_router
from app.shared.testing import requires_database
from tests.test_gap1_p1_02_engagement_jobs import (  # noqa: F401 - fixtures
    HUB_KEY,
    TENANT,
    TenantSession,
    World,
    _plain,
    ADMIN_URL,
    admin_fetch,
    engine,
    hub_headers,
    body as engagement_body,
    ok,
    settings,
    world,
)

pytestmark = [requires_database, pytest.mark.asyncio]

SUPPORT_KEY = "p105-support-key-" + uuid4().hex  # generated per run, never a real key
HUB_ONLY_KEY = "p105-hub-key-" + uuid4().hex


@pytest.fixture
def keys(settings, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "service_keys",
                        f"prachub:{hash_key(HUB_KEY)}:engagements|events;pracsupport:{hash_key(SUPPORT_KEY)}:support;"
                        f"hubonly:{hash_key(HUB_ONLY_KEY)}:engagements")
    return settings


def api(engine, user: UUID) -> httpx.AsyncClient:
    app = FastAPI()
    install_exception_handlers(app)
    app.include_router(engagement_router)
    app.include_router(support_router)
    app.include_router(support_staff_router, prefix="/api/v1")
    app.include_router(jobs_router, prefix="/api/v1")
    maker = async_sessionmaker(engine, class_=TenantSession, expire_on_commit=False)

    async def session() -> AsyncIterator[AsyncSession]:
        async with maker() as db:
            yield db

    async def principal(request: Request) -> Principal:
        async with maker() as auth_session:
            await _bind_principal_tenant(
                request=request, session=auth_session, repository=IdentityAccessRepository(auth_session), user_id=user,
            )
        return Principal(user_id=user, email=f"{user}@example.test", display_name="UAT")

    app.dependency_overrides[get_db_session] = session
    app.dependency_overrides[get_current_principal] = principal
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def sup(key: str = SUPPORT_KEY, tenant: str = TENANT) -> dict[str, str]:
    return {"X-Prac-Service-Key": key, "X-Prac-Tenant": tenant}


def link_body(job_id: str, status: str = "open", **over: Any) -> dict[str, Any]:
    return {"job_id": job_id, "ticket_title": "UAT-GAP1-P1-05 printer not working", "ticket_status": status,
            "ticket_url": "http://support.test/support/agent/tickets/INC-0001", **over}


async def new_job(engine, w: World) -> str:
    async with api(engine, w.admin) as c:
        out = ok(await c.post("/api/int/engagement-jobs", json=engagement_body(w), headers=hub_headers(w)), 201)
    return out["job_id"]


async def test_link_upsert_is_idempotent_and_both_reads_show_it(world: World, keys, engine) -> None:
    w = world
    job_id = await new_job(engine, w)
    async with api(engine, w.admin) as c:
        first = ok(await c.put("/api/int/support-links/INC-0001", json=link_body(job_id), headers=sup()), 201)
        assert first["created"] is True and first["job_id"] == job_id
        assert first["status"] == "NOT_STARTED" and first["checklist"]["total"] >= 1
        assert first["url"].endswith(f"/jobs/job-details/{job_id}/checklist")
        again = ok(await c.put("/api/int/support-links/INC-0001", json=link_body(job_id, status="resolved"), headers=sup()), 200)
        assert again["created"] is False
        rows = await admin_fetch("SELECT * FROM support_ticket_links WHERE organization_id=$1", w.org)
        assert len(rows) == 1 and rows[0]["ticket_status"] == "resolved"

        live = ok(await c.get("/api/int/support-links/INC-0001", headers=sup()))
        assert [j["job_id"] for j in live["jobs"]] == [job_id]

        staff = ok(await c.get(f"/api/v1/jobs/{job_id}/support-links", params={"organization_id": str(w.org)}))
        assert staff["items"][0]["ticket_number"] == "INC-0001" and staff["items"][0]["ticket_status"] == "resolved"

        r = await c.delete("/api/int/support-links/INC-0001", params={"job_id": job_id}, headers=sup())
        assert r.status_code == 204
        assert ok(await c.get("/api/int/support-links/INC-0001", headers=sup()))["jobs"] == []


async def test_scope_tenant_and_unknown_job_are_refused(world: World, keys, engine) -> None:
    w = world
    job_id = await new_job(engine, w)
    async with api(engine, w.admin) as c:
        r = await c.put("/api/int/support-links/INC-0002", json=link_body(job_id), headers={"X-Prac-Tenant": TENANT})
        assert r.status_code == 401
        r = await c.put("/api/int/support-links/INC-0002", json=link_body(job_id), headers=sup(key=HUB_ONLY_KEY))
        assert r.status_code == 403  # a key without scope "support"
        r = await c.put("/api/int/support-links/INC-0002", json=link_body(job_id), headers=sup(tenant="other-firm"))
        assert r.status_code == 403 and "tenant" in r.text.lower()
        r = await c.put("/api/int/support-links/INC-0002", json=link_body(str(uuid4())), headers=sup())
        assert r.status_code == 404 and "job_not_found" in r.text
    assert await admin_fetch("SELECT id FROM support_ticket_links WHERE organization_id=$1", w.org) == []


async def test_staff_route_follows_job_visibility(world: World, keys, engine) -> None:
    w = world
    job_id = await new_job(engine, w)
    async with api(engine, w.admin) as c:
        ok(await c.put("/api/int/support-links/INC-0003", json=link_body(job_id), headers=sup()), 201)
    # A member of the organization who is not in the job's workspace: the job (and its links) stay hidden.
    outsider = uuid4()
    conn = await asyncpg.connect(_plain(ADMIN_URL))
    try:
        await conn.execute(
            "INSERT INTO users (id,email,email_normalized,display_name,status,version,primary_organization_id)"
            " VALUES ($1,$2,$2,'UAT Outsider','ACTIVE',1,$3)", outsider, f"{outsider}@example.test", w.org)
        await conn.execute(
            "INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version) VALUES ($1,$2,$3,'ACTIVE',false,1)",
            uuid4(), w.org, outsider)
        role = await conn.fetchval("SELECT id FROM roles WHERE key='organization_member' AND organization_id IS NULL")
        await conn.execute(
            "INSERT INTO role_assignments (id, organization_id, principal_type, principal_id, role_id, scope_type, scope_id,"
            " source, version) VALUES ($1,$2,'USER',$3,$4,'ORGANIZATION',$2,'MANUAL',1)", uuid4(), w.org, outsider, role)
    finally:
        await conn.close()
    async with api(engine, outsider) as c:
        r = await c.get(f"/api/v1/jobs/{job_id}/support-links", params={"organization_id": str(w.org)})
        assert r.status_code in (403, 404), r.text
        assert "INC-0003" not in r.text
