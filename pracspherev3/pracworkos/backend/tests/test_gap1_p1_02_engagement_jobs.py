"""gap1 P1-02: PracHub engagement -> PracWorkOS job -> PracFinance billing request.

Runs only when ``PRACWORKOS_TEST_DATABASE_URL`` points at a throwaway database migrated to the current head
(runtime role, so RLS applies) and ``PRACWORKOS_TEST_ADMIN_DATABASE_URL`` at its owner; the system roles and
grants must exist (``scripts/replay_role_grants.py``). PracFinance is faked with httpx.MockTransport. Every
test builds its own organization, users, workspace, client and template with fresh ids.
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI, Request
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from app.core.config import get_platform_settings
from app.core.dependencies import get_db_session
from app.core.exception_handlers import install_exception_handlers
from app.core.resources import _apply_tenant_settings
from app.core.tenant_scope import apply_session_tenant, worker_tenant_scope
from app.modules.engagement_link import sender
from app.modules.engagement_link.router import router as int_router
from app.modules.identity_access.permissions import Principal, _bind_principal_tenant, get_current_principal
from app.modules.identity_access.repository import IdentityAccessRepository
from app.modules.jobs.router import router as jobs_router
from app.modules.prachub import outbox
from app.modules.prachub.service_auth import hash_key
from app.modules.work_automation.runner import registered_handlers
from app.shared.testing import requires_database

pytestmark = [requires_database, pytest.mark.asyncio]

DB_URL = os.getenv("PRACWORKOS_TEST_DATABASE_URL", "")
ADMIN_URL = os.getenv("PRACWORKOS_TEST_ADMIN_DATABASE_URL") or DB_URL
TENANT = "uat-tenant-p102"
HUB_KEY = "p102-hub-key-" + uuid4().hex  # generated per run, never a real key
EVENTS_ONLY_KEY = "p102-events-key-" + uuid4().hex
FIN_KEY = "p102-fin-key-" + uuid4().hex
WEB = "http://workos.test"
TEMPLATE_ITEMS = ["Collect documents", "Prepare form", "Client sign-off"]


def _plain(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://").replace("postgresql+psycopg://", "postgresql://")


@dataclass
class World:
    org: UUID = field(default_factory=uuid4)
    admin: UUID = field(default_factory=uuid4)
    ws: UUID = field(default_factory=uuid4)
    client: UUID = field(default_factory=uuid4)
    party: str = field(default_factory=lambda: str(uuid4()))
    tag: str = field(default_factory=lambda: uuid4().hex[:8])

    @property
    def slug(self) -> str:
        return f"p102-{self.tag}"

    @property
    def template_code(self) -> str:
        return f"UAT-P102-{self.tag}"


async def _role(conn, key: str) -> UUID:
    role = await conn.fetchval("SELECT id FROM roles WHERE key=$1 AND organization_id IS NULL", key)
    assert role is not None, f"system role {key} missing: run scripts/replay_role_grants.py"
    return role


@pytest_asyncio.fixture
async def world() -> AsyncIterator[World]:
    w = World()
    conn = await asyncpg.connect(_plain(ADMIN_URL))
    try:
        await conn.execute(
            "INSERT INTO users (id,email,email_normalized,display_name,status,version) VALUES ($1,$2,$2,'UAT Admin','ACTIVE',1)",
            w.admin, f"{w.admin}@example.test")
        await conn.execute(
            "INSERT INTO organizations (id,slug,name,kind,status,created_by_user_id,version) VALUES ($1,$2,$3,'TEAM','ACTIVE',$4,1)",
            w.org, w.slug, f"UAT-GAP1-P1-02 firm {w.tag}", w.admin)
        await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id=$2", w.org, w.admin)
        await conn.execute(
            "INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version) VALUES ($1,$2,$3,'ACTIVE',false,1)",
            uuid4(), w.org, w.admin)
        await conn.execute(
            "INSERT INTO workspaces (id,organization_id,name,slug,workspace_type,status,owner_user_id,version)"
            " VALUES ($1,$2,'UAT office',$3,'OFFICE','ACTIVE',$4,1)", w.ws, w.org, f"p102-{w.ws.hex[:10]}", w.admin)
        await conn.execute(
            "INSERT INTO memberships (id, workspace_id, organization_id, user_id, status, version) VALUES ($1,$2,$3,$4,'ACTIVE',1)",
            uuid4(), w.ws, w.org, w.admin)
        for key, scope_type, scope_id in (("organization_admin", "ORGANIZATION", w.org), ("workspace_admin", "WORKSPACE", w.ws)):
            await conn.execute(
                "INSERT INTO role_assignments (id, organization_id, principal_type, principal_id, role_id, scope_type, scope_id,"
                " source, version) VALUES ($1,$2,'USER',$3,$4,$5,$6,'MANUAL',1)",
                uuid4(), w.org, w.admin, await _role(conn, key), scope_type, scope_id)
        await conn.execute(
            "INSERT INTO office_clients (id, organization_id, workspace_id, reference_code, name, status, created_by_user_id,"
            " party_id, party_name, version) VALUES ($1,$2,$3,$4,'UAT-GAP1-P1-02 Client Pvt Ltd','ACTIVE',$5,$6,"
            "'UAT-GAP1-P1-02 Client Pvt Ltd',1)", w.client, w.org, w.ws, f"CL-{w.tag}", w.admin, w.party)
        await conn.execute(
            "INSERT INTO jobs_templates (id, organization_id, created_by_user_id, code, name, status, checklist_items, version)"
            " VALUES ($1,$2,$3,$4,$5,'ACTIVE',$6::jsonb,1)",
            uuid4(), w.org, w.admin, w.template_code, f"UAT ROC filing {w.tag}",
            json.dumps([{"title": t, "mandatory": True} for t in TEMPLATE_ITEMS]))
    finally:
        await conn.close()
    yield w


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, world: World):
    s = get_platform_settings()
    monkeypatch.setattr(s, "pracworkos_hub_organization", world.slug)
    monkeypatch.setattr(s, "pracworkos_hub_events_enabled", True)
    monkeypatch.setattr(s, "pracauth_tenant_id", TENANT)
    monkeypatch.setattr(s, "pracworkos_public_web_url", WEB)
    monkeypatch.setattr(s, "pracworkos_engagement_jobs_run_as", None)
    monkeypatch.setattr(s, "service_keys",
                        f"prachub:{hash_key(HUB_KEY)}:engagements|events;hubevents:{hash_key(EVENTS_ONLY_KEY)}:events")
    monkeypatch.setattr(s, "pracfinance_url", "http://finance.test")
    monkeypatch.setattr(s, "pracfinance_service_key", FIN_KEY)
    outbox.reset_cache()
    outbox.install()
    yield s
    outbox.reset_cache()


class FakeFinance:
    """PracFinance POST /api/int/billing-requests: one request per Idempotency-Key."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.by_key: dict[str, dict] = {}
        self.mode = "draft"  # draft | needs_customer | error

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("X-Prac-Service-Key") != FIN_KEY:
            return httpx.Response(401, json={"code": "invalid_service_key"})
        if request.headers.get("X-Prac-Tenant") != TENANT:
            return httpx.Response(403, json={"code": "tenant_mismatch"})
        if self.mode == "error":
            return httpx.Response(503, text="maintenance")
        key = request.headers["Idempotency-Key"]
        if self.mode == "needs_customer":
            return httpx.Response(202, json={"request_id": "req-1", "status": "needs_customer", "created": True,
                                             "message": "No billing customer for this party", "invoice_id": None,
                                             "invoice_number": None})
        if key in self.by_key:
            return httpx.Response(200, json={**self.by_key[key], "created": False})
        reply = {"request_id": f"req-{len(self.by_key) + 1}", "status": "invoice_drafted", "message": "Draft invoice created",
                 "invoice_id": str(uuid4()), "invoice_number": f"DRAFT-{len(self.by_key) + 1}"}
        self.by_key[key] = reply
        return httpx.Response(202, json={**reply, "created": True})

    def bodies(self) -> list[dict]:
        return [json.loads(r.content) for r in self.requests]


@pytest.fixture
def finance(settings):
    fake = FakeFinance()
    sender.set_transport(httpx.MockTransport(fake.handler))
    yield fake
    sender.set_transport(None)


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(_plain(DB_URL).replace("postgresql://", "postgresql+asyncpg://"))
    yield eng
    await eng.dispose()


class TenantSyncSession(Session):
    """Like the app's session factory: every transaction gets the tenant GUC of the bound context."""


event.listen(TenantSyncSession, "after_begin", _apply_tenant_settings)


class TenantSession(AsyncSession):
    sync_session_class = TenantSyncSession


def api(engine, user: UUID) -> httpx.AsyncClient:
    app = FastAPI()
    install_exception_handlers(app)
    app.include_router(int_router)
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


def body(w: World, **over: Any) -> dict[str, Any]:
    return {"engagement_id": f"eng-{w.tag}", "engagement_reference": f"ENG-{w.tag.upper()}",
            "engagement_title": "UAT annual ROC compliance", "party_id": w.party, "service_code": "ROC-AOC4",
            "service_name": "Annual ROC filing", "checklist_template_ref": w.template_code, "due_date": "2026-12-15",
            **over}


def hub_headers(w: World, key: str = HUB_KEY, tenant: str = TENANT, idem: str | None = "auto") -> dict[str, str]:
    h = {"X-Prac-Service-Key": key, "X-Prac-Tenant": tenant}
    if idem:
        h["Idempotency-Key"] = f"eng-{w.tag}:ROC-AOC4:job" if idem == "auto" else idem
    return h


def ok(response: httpx.Response, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json() if response.content else None


async def admin_fetch(sql: str, *args: Any) -> list[asyncpg.Record]:
    conn = await asyncpg.connect(_plain(ADMIN_URL))
    try:
        return await conn.fetch(sql, *args)
    finally:
        await conn.close()


async def run_sender(engine, org: UUID, now: datetime | None = None) -> dict[str, int]:
    maker = async_sessionmaker(engine, class_=TenantSession, expire_on_commit=False)
    with worker_tenant_scope(organization_id=org):
        async with maker() as session:
            async with session.begin():
                await apply_session_tenant(session, organization_id=org)
                return await sender.send_pending(session, org, now=now)


async def start(engine, w: World) -> dict:
    async with api(engine, w.admin) as c:
        return ok(await c.post("/api/int/engagement-jobs", json=body(w), headers=hub_headers(w)), 201)


async def items(engine, w: World, job_id: str) -> list[dict]:
    async with api(engine, w.admin) as c:
        page = ok(await c.get("/api/v1/jobs/checklist-items", params={"job_id": job_id, "limit": 50, "sort": "position"}))
    return sorted(page["items"], key=lambda i: i["position"])


async def tick(engine, w: World, item_id: str, status: str = "COMPLETED") -> None:
    async with api(engine, w.admin) as c:
        ok(await c.patch(f"/api/v1/jobs/checklist-items/{item_id}", json={"status": status}))


async def billing_row(job_id: str) -> asyncpg.Record:
    return (await admin_fetch("SELECT * FROM engagement_jobs WHERE job_id=$1", UUID(job_id)))[0]


# ------------------------------------------------------------------------------------------------- create
async def test_create_job_from_engagement_with_template_checklist_and_billing_item(world: World, settings, engine) -> None:
    w = world
    out = await start(engine, w)
    assert out["created"] is True
    assert out["title"] == f"ENG-{w.tag.upper()} Annual ROC filing"
    assert out["reference_code"] and out["status"] == "NOT_STARTED"
    assert out["url"] == f"{WEB}/jobs/job-details/{out['job_id']}/checklist"
    assert out["checklist"] == {"done": 0, "total": 4}

    job = (await admin_fetch("SELECT * FROM office_jobs WHERE id=$1", UUID(out["job_id"])))[0]
    assert job["client_id"] == w.client and job["workspace_id"] == w.ws
    assert job["confidentiality"] == "NORMAL" and job["created_by_user_id"] == w.admin  # run-as = workspace owner
    assert job["due_at"].date().isoformat() == "2026-12-15"

    rows = await items(engine, w, out["job_id"])
    assert [r["title"] for r in rows] == [*TEMPLATE_ITEMS, "Raise invoice (billing)"]
    assert rows[-1]["item_type"] == "OPTIONAL"
    link = await billing_row(out["job_id"])
    assert str(link["billing_item_id"]) == rows[-1]["id"]
    assert link["billing_status"] == "none" and link["organization_id"] == w.org
    assert link["engagement_id"] == f"eng-{w.tag}" and link["party_id"] == w.party

    # Normal job path: meta row (template recorded), creation activity, PracHub outbox job.created with the party.
    meta = (await admin_fetch("SELECT template_id FROM jobs_job_meta WHERE job_id=$1", UUID(out["job_id"])))[0]
    assert meta["template_id"] is not None
    acts = {r["event_type"] for r in await admin_fetch("SELECT event_type FROM jobs_activity WHERE job_id=$1", UUID(out["job_id"]))}
    assert {"job.created", "job.engagement_linked"} <= acts
    events = await admin_fetch("SELECT payload FROM prachub_outbox WHERE organization_id=$1 AND action='job.created'", w.org)
    assert len(events) == 1 and json.loads(events[0]["payload"])["party_id"] == w.party

    # Replay (same engagement + service): same job, no second row.
    async with api(engine, w.admin) as c:
        again = ok(await c.post("/api/int/engagement-jobs", json=body(w), headers=hub_headers(w)), 200)
    assert again["created"] is False and again["job_id"] == out["job_id"]
    assert len(await admin_fetch("SELECT id FROM office_jobs WHERE client_id=$1", w.client)) == 1
    assert len(await admin_fetch("SELECT id FROM engagement_jobs WHERE organization_id=$1", w.org)) == 1


async def test_unmatched_template_still_creates_job_with_billing_item(world: World, settings, engine) -> None:
    w = world
    async with api(engine, w.admin) as c:
        out = ok(await c.post("/api/int/engagement-jobs", json=body(w, checklist_template_ref="NO-SUCH-TEMPLATE"),
                              headers=hub_headers(w)), 201)
    assert out["checklist"] == {"done": 0, "total": 1}


async def test_service_auth_tenant_and_idempotency_key(world: World, settings, engine) -> None:
    w = world
    async with api(engine, w.admin) as c:
        r = await c.post("/api/int/engagement-jobs", json=body(w), headers={"X-Prac-Tenant": TENANT, "Idempotency-Key": "k"})
        assert r.status_code == 401
        r = await c.post("/api/int/engagement-jobs", json=body(w), headers=hub_headers(w, key="wrong-key"))
        assert r.status_code == 401
        r = await c.post("/api/int/engagement-jobs", json=body(w), headers=hub_headers(w, key=EVENTS_ONLY_KEY))
        assert r.status_code == 403 and r.json()["code"] == "scope_denied"
        r = await c.post("/api/int/engagement-jobs", json=body(w), headers=hub_headers(w, tenant="another-firm"))
        assert r.status_code == 403 and r.json()["code"] == "tenant_mismatch"
        r = await c.post("/api/int/engagement-jobs", json=body(w), headers=hub_headers(w, idem=None))
        assert r.status_code == 400 and r.json()["code"] == "idempotency_key_required"
        r = await c.get(f"/api/int/engagement-jobs/{uuid4()}", headers=hub_headers(w, idem=None))
        assert r.status_code == 404
        r = await c.get(f"/api/int/engagement-jobs/{uuid4()}", headers=hub_headers(w, tenant="another-firm", idem=None))
        assert r.status_code == 403
    assert await admin_fetch("SELECT id FROM office_jobs WHERE client_id=$1", w.client) == []


async def test_no_linked_client_is_422(world: World, settings, engine) -> None:
    w = world
    async with api(engine, w.admin) as c:
        r = await c.post("/api/int/engagement-jobs", json=body(w, party_id=str(uuid4())), headers=hub_headers(w))
    assert r.status_code == 422 and r.json()["code"] == "no_client"
    assert "Link the party" in r.json()["detail"]
    assert await admin_fetch("SELECT id FROM engagement_jobs WHERE organization_id=$1", w.org) == []


# ------------------------------------------------------------------------------------------------ billing
async def test_billing_item_ticked_after_a_later_item_drafts_one_invoice(world: World, finance: FakeFinance, engine) -> None:
    w = world
    assert "engagement_link.billing" in registered_handlers()
    out = await start(engine, w)
    rows = await items(engine, w, out["job_id"])

    await tick(engine, w, rows[2]["id"])  # a later template item first: any order, nothing is sent
    assert (await billing_row(out["job_id"]))["billing_status"] == "none"
    await tick(engine, w, rows[-1]["id"])  # the billing item
    link = await billing_row(out["job_id"])
    assert link["billing_status"] == "pending" and link["billing_trigger"] == "billing_item"

    res = await run_sender(engine, w.org)
    assert res["drafted"] == 1
    assert len(finance.requests) == 1
    req = finance.requests[0]
    assert req.url.path == "/api/int/billing-requests"
    assert req.headers["Idempotency-Key"] == f"eng-{w.tag}:ROC-AOC4"
    assert req.headers["X-Prac-Tenant"] == TENANT
    assert finance.bodies()[0] == {
        "engagement_id": f"eng-{w.tag}", "service_code": "ROC-AOC4", "party_id": w.party, "source_app": "pracworkos",
        "source_type": "job", "source_id": out["job_id"], "source_label": out["reference_code"], "job_id": out["job_id"],
    }
    link = await billing_row(out["job_id"])
    assert link["billing_status"] == "invoice_drafted" and link["finance_invoice_number"] == "DRAFT-1"

    # Completing the job and unticking/reticking the item never send a second request.
    await tick(engine, w, rows[-1]["id"], "NOT_STARTED")
    await tick(engine, w, rows[-1]["id"])
    async with api(engine, w.admin) as c:
        ok(await c.patch(f"/api/v1/jobs/{out['job_id']}", json={"status": "COMPLETED"}))
    await run_sender(engine, w.org, now=datetime.now(UTC) + timedelta(days=1))
    assert len(finance.requests) == 1
    assert (await billing_row(out["job_id"]))["billing_status"] == "invoice_drafted"

    async with api(engine, w.admin) as c:
        got = ok(await c.get(f"/api/int/engagement-jobs/{out['job_id']}", headers=hub_headers(w, idem=None)))
    assert got["engagement_id"] == f"eng-{w.tag}" and got["status"] == "COMPLETED"
    assert got["checklist"] == {"done": 2, "total": 4}
    assert got["billing"]["status"] == "invoice_drafted" and got["billing"]["invoice_number"] == "DRAFT-1"
    assert got["billing"]["invoice_id"] and got["billing"]["error"] is None
    acts = {r["event_type"] for r in await admin_fetch("SELECT event_type FROM jobs_activity WHERE job_id=$1", UUID(out["job_id"]))}
    assert {"billing.requested", "billing.invoice_drafted"} <= acts


async def test_job_completion_triggers_billing_with_retries(world: World, finance: FakeFinance, settings, engine,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    w = world
    out = await start(engine, w)
    async with api(engine, w.admin) as c:
        ok(await c.patch(f"/api/v1/jobs/{out['job_id']}", json={"status": "COMPLETED"}))
    link = await billing_row(out["job_id"])
    assert link["billing_status"] == "pending" and link["billing_trigger"] == "job_completed"

    # Not configured: stays pending with the reason, nothing sent.
    monkeypatch.setattr(settings, "pracfinance_url", "")
    await run_sender(engine, w.org)
    link = await billing_row(out["job_id"])
    assert link["billing_status"] == "pending" and link["billing_error"] == "PracFinance not configured"
    assert finance.requests == []
    monkeypatch.setattr(settings, "pracfinance_url", "http://finance.test")

    # 5xx: failed, attempts + backoff; not retried before next_attempt_at.
    finance.mode = "error"
    await run_sender(engine, w.org)
    link = await billing_row(out["job_id"])
    assert link["billing_status"] == "failed" and link["billing_attempts"] == 1 and "503" in link["billing_error"]
    assert link["billing_next_attempt_at"] > datetime.now(UTC)
    await run_sender(engine, w.org)
    assert len(finance.requests) == 1

    # PracFinance cannot bill yet (no customer): kept with the reason, retried on the backoff.
    finance.mode = "needs_customer"
    await run_sender(engine, w.org, now=datetime.now(UTC) + timedelta(hours=2))
    link = await billing_row(out["job_id"])
    assert link["billing_status"] == "needs_customer" and link["billing_error"] == "No billing customer for this party"

    finance.mode = "draft"
    await run_sender(engine, w.org, now=datetime.now(UTC) + timedelta(hours=4))
    link = await billing_row(out["job_id"])
    assert link["billing_status"] == "invoice_drafted" and link["billing_error"] is None
    assert len(finance.requests) == 3
    assert {r.headers["Idempotency-Key"] for r in finance.requests} == {f"eng-{w.tag}:ROC-AOC4"}

    # Ticking the billing item afterwards does not ask again.
    rows = await items(engine, w, out["job_id"])
    await tick(engine, w, rows[-1]["id"])
    await run_sender(engine, w.org, now=datetime.now(UTC) + timedelta(days=1))
    assert len(finance.requests) == 3


async def test_unticking_does_not_cancel_a_queued_request(world: World, finance: FakeFinance, engine) -> None:
    w = world
    out = await start(engine, w)
    rows = await items(engine, w, out["job_id"])
    await tick(engine, w, rows[-1]["id"])
    await tick(engine, w, rows[-1]["id"], "NOT_STARTED")
    assert (await billing_row(out["job_id"]))["billing_status"] == "pending"
    await run_sender(engine, w.org)
    assert (await billing_row(out["job_id"]))["billing_status"] == "invoice_drafted"
    assert len(finance.requests) == 1
