"""Service Tickets end-to-end scenario against a disposable PostgreSQL.

Runs only when ``PRACWORKOS_TEST_DATABASE_URL`` points at a database that already has the
alembic chain applied up to ``service_0001`` (asyncpg URL, e.g.
``postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/svctest``).  The test seeds its own
organizations/users with fresh ids and never touches other data.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.dependencies import get_db_session
from app.core.exception_handlers import install_exception_handlers
from app.modules.identity_access.permissions import Principal, get_current_principal
from app.modules.service_tickets.router import routers
from app.shared.testing import requires_database

pytestmark = [requires_database, pytest.mark.asyncio]

DB_URL = os.getenv("PRACWORKOS_TEST_DATABASE_URL", "")


# PRACWORKOS_TEST_DATABASE_URL = the app's connection (runtime role: RLS applies);
# PRACWORKOS_TEST_ADMIN_DATABASE_URL = owner used by fixtures to seed / clean up (defaults to the same).
ADMIN_URL = os.getenv("PRACWORKOS_TEST_ADMIN_DATABASE_URL") or DB_URL


def _plain(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://").replace("postgresql+psycopg://", "postgresql://")


def _app_dsn() -> str:
    return _plain(DB_URL)


def _dsn() -> str:
    """Fixture (owner) connection."""
    return _plain(ADMIN_URL)


def _sqlalchemy_url() -> str:
    return _app_dsn().replace("postgresql://", "postgresql+asyncpg://")


class World:
    def __init__(self) -> None:
        self.org_a, self.org_b = uuid4(), uuid4()
        self.owner, self.member, self.outsider = uuid4(), uuid4(), uuid4()
        self.ws_office, self.ws_finance, self.ws_other = uuid4(), uuid4(), uuid4()


@pytest_asyncio.fixture
async def world() -> AsyncIterator[World]:
    w = World()
    conn = await asyncpg.connect(_dsn())
    try:
        tag = w.org_a.hex[:8]
        for uid, name in ((w.owner, "Sai Kumar"), (w.member, "Mia Member"), (w.outsider, "Olly Outsider")):
            await conn.execute(
                "INSERT INTO users (id,email,email_normalized,display_name,status,version) "
                "VALUES ($1,$2,$2,$3,'ACTIVE',1)",
                uid, f"{uid}@example.test", name,
            )
        for org, owner, slug in ((w.org_a, w.owner, f"svc-a-{tag}"), (w.org_b, w.outsider, f"svc-b-{tag}")):
            await conn.execute(
                "INSERT INTO organizations (id,slug,name,kind,status,created_by_user_id,version) "
                "VALUES ($1,$2,$2,'COMPANY','ACTIVE',$3,1)",
                org, slug, owner,
            )
        await conn.execute(
            "UPDATE users SET primary_organization_id=$1 WHERE id IN ($2,$3)", w.org_a, w.owner, w.member
        )
        await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id=$2", w.org_b, w.outsider)
        for ws, org, name, kind, owner in (
            (w.ws_office, w.org_a, "Office", "OFFICE", w.owner),
            (w.ws_finance, w.org_a, "Finance", "FINANCE", w.owner),
            (w.ws_other, w.org_b, "Other Office", "OFFICE", w.outsider),
        ):
            await conn.execute(
                "INSERT INTO workspaces (id,organization_id,name,slug,workspace_type,status,owner_user_id,version) "
                "VALUES ($1,$2,$3,$4,$5,'ACTIVE',$6,1)",
                ws, org, name, f"{name.lower().replace(' ', '-')}-{ws.hex[:6]}", kind, owner,
            )
        memberships = ((w.org_a, w.owner, True), (w.org_a, w.member, False), (w.org_b, w.outsider, True))
        for org, user, owner in memberships:
            mid = uuid4()
            await conn.execute(
                "INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version) "
                "VALUES ($1,$2,$3,'ACTIVE',$4,1)",
                mid, org, user, owner,
            )
            if owner:
                await conn.execute(
                    "INSERT INTO role_assignments "
                    "(id, organization_id, principal_type, principal_id, role_id, scope_type, scope_id, version) "
                    "SELECT $1, $2, 'USER', $3, id, 'ORGANIZATION', $2, 1 FROM roles WHERE key='organization_owner'",
                    uuid4(), org, user,
                )
    finally:
        await conn.close()
    yield w


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(_sqlalchemy_url())
    yield eng
    await eng.dispose()


def make_client(engine, org: UUID, user: UUID, name: str) -> httpx.AsyncClient:
    app = FastAPI()
    install_exception_handlers(app)
    for router in routers:
        app.include_router(router, prefix="/api/v1")
    maker = async_sessionmaker(engine, expire_on_commit=False)

    async def session() -> AsyncIterator[AsyncSession]:
        async with maker() as db:
            yield db

    async def principal() -> Principal:
        return Principal(user_id=user, email=f"{user}@example.test", display_name=name)

    app.dependency_overrides[get_db_session] = session
    app.dependency_overrides[get_current_principal] = principal

    @app.middleware("http")
    async def inject_org(request, call_next):  # noqa: ANN001
        request.state.organization_id = org
        return await call_next(request)

    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _ok(response: httpx.Response, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json() if response.content else None


async def test_ticket_lifecycle_and_screens(world: World, engine) -> None:
    api = make_client(engine, world.org_a, world.owner, "Sai Kumar")
    base = "/api/v1/service"
    now = datetime.now(UTC)

    # --- configuration defaults, category, team, member
    seeded = _ok(await api.post(f"{base}/settings/seed-defaults"), 201)["created"]
    assert seeded["priorities"] == 4
    assert _ok(await api.post(f"{base}/settings/seed-defaults"), 201)["created"] == {}  # idempotent
    _ok(await api.post(f"{base}/categories", json={"name": "IT Support", "default_team": "IT Support"}), 201)
    team = _ok(await api.post(f"{base}/teams", json={"name": "IT Support", "lead_name": "Ramesh"}), 201)
    assert team["code"] == "T001"
    _ok(
        await api.post(
            f"{base}/team-members",
            json={"team_id": team["id"], "name": "Ramesh", "availability": "AVAILABLE"},
        ),
        201,
    )

    # --- tickets
    t1 = _ok(
        await api.post(
            f"{base}/tickets",
            json={
                "subject": "Email not syncing on Outlook",
                "priority": "HIGH",
                "category": "IT Support",
                "workspace_id": str(world.ws_office),
            },
        ),
        201,
    )
    assert t1["number"] == 1001 and t1["display_ref"] == "#1001"
    assert t1["team"] == "IT Support" and t1["sla_policy"] == "SLA-HIGH"
    assert t1["sla_state"] == "WITHIN_SLA" and t1["workspace_name"] == "Office"
    assert t1["requester_name"] == "Sai Kumar"
    t2 = _ok(
        await api.post(
            f"{base}/tickets",
            json={"subject": "Printer not working", "priority": "LOW", "category": "IT Support"},
        ),
        201,
    )
    t3 = _ok(
        await api.post(
            f"{base}/tickets",
            json={
                "subject": "GST filing",
                "priority": "CRITICAL",
                "workspace_id": str(world.ws_finance),
                "due_at": (now - timedelta(hours=1)).isoformat(),
            },
        ),
        201,
    )
    assert t2["number"] == 1002 and t3["number"] == 1003
    assert t3["sla_state"] == "BREACHED" and t3["is_overdue"] is True

    page = _ok(await api.get(f"{base}/tickets"))
    assert page["total"] == 3
    assert _ok(await api.get(f"{base}/tickets", params={"scope": "unassigned"}))["total"] == 3
    assert _ok(await api.get(f"{base}/tickets", params={"sla": "breached"}))["total"] == 1
    assert _ok(await api.get(f"{base}/tickets", params={"q": "#1002"}))["total"] == 1
    assert _ok(await api.get(f"{base}/tickets", params={"scope": "mine"}))["total"] == 3
    stats = _ok(await api.get(f"{base}/tickets/stats", params={"group_by": "priority"}))
    assert stats["counts"] == {"HIGH": 1, "LOW": 1, "CRITICAL": 1}

    # auto-assign: t1/t2 have the IT team, t3 has no team and must be skipped
    result = _ok(await api.post(f"{base}/tickets/auto-assign", json={}))
    assert result["updated"] == 2 and len(result["skipped"]) == 1
    t1 = _ok(await api.get(f"{base}/tickets/{t1['id']}"))
    assert t1["assignee_name"] == "Ramesh" and t1["status"] == "TRIAGED"

    t3 = _ok(await api.post(f"{base}/tickets/{t3['id']}/assign", json={"assignee_name": "Akhil"}))
    assert t3["status"] == "TRIAGED"

    # optimistic locking
    updated = _ok(await api.patch(f"{base}/tickets/{t1['id']}", json={"status": "IN_PROGRESS", "version": t1["version"]}))
    assert updated["status"] == "IN_PROGRESS"
    stale = await api.patch(f"{base}/tickets/{t1['id']}", json={"subject": "x", "version": t1["version"]})
    assert stale.status_code == 409

    # priority change re-derives the deadline
    before_due = updated["due_at"]
    bumped = _ok(await api.patch(f"{base}/tickets/{t1['id']}", json={"priority": "CRITICAL"}))
    assert bumped["due_at"] != before_due and bumped["sla_policy"] == "SLA-CRITICAL"

    # --- activity log + first response via comment
    _ok(
        await api.post(
            f"{base}/comments",
            json={"ticket_id": t1["id"], "body": "Looking into it", "comment_type": "AGENT_REPLY"},
        ),
        201,
    )
    t1 = _ok(await api.get(f"{base}/tickets/{t1['id']}"))
    assert t1["first_response_at"] is not None
    comments = _ok(await api.get(f"{base}/comments", params={"ticket_id": t1["id"]}))
    assert comments["total"] == 1
    assert comments["items"][0]["ticket"]["number"] == 1001
    assert comments["items"][0]["ticket"]["workspace_name"] == "Office"
    assert comments["items"][0]["author_name"] == "Sai Kumar"
    events = _ok(await api.get(f"{base}/activity", params={"ticket_id": t1["id"], "limit": 100}))["items"]
    kinds = {e["event_type"] for e in events}
    assert {"TICKET_CREATED", "ASSIGNED", "STATUS_CHANGED", "PRIORITY_CHANGED", "COMMENT_ADDED"} <= kinds
    assert all(e["code"].startswith("EVT-") for e in events)

    # --- resolve -> reopen
    resolved = _ok(
        await api.post(
            f"{base}/tickets/{t1['id']}/resolve",
            json={"resolution_category": "Software Issue", "root_cause": "Config Error", "resolution_summary": "Reconfigured"},
        )
    )
    assert resolved["status"] == "RESOLVED" and resolved["resolved_at"] and resolved["sla_state"] in ("MET", "BREACHED")
    again = await api.post(f"{base}/tickets/{t1['id']}/escalate", json={"reason": "late"})
    assert again.status_code == 409
    reopened = _ok(await api.post(f"{base}/tickets/{t1['id']}/reopen", json={"reason": "INCOMPLETE_FIX"}))
    assert reopened["status"] == "OPEN" and reopened["reopen_count"] == 1 and reopened["resolved_at"] is None
    reopens = _ok(await api.get(f"{base}/reopens"))
    assert reopens["total"] == 1 and reopens["items"][0]["reason"] == "INCOMPLETE_FIX"
    assert reopens["items"][0]["previous_resolution"] == "Reconfigured"
    assert _ok(await api.get(f"{base}/tickets", params={"scope": "reopened"}))["total"] == 1
    assert (await api.post(f"{base}/tickets/{t3['id']}/reopen", json={})).status_code == 409

    # --- close, confirm, archive
    closed = _ok(await api.post(f"{base}/tickets/{t2['id']}/close", json={"closing_notes": "done"}))
    assert closed["status"] == "CLOSED" and closed["closure_confirmation"] == "PENDING"
    assert closed["closed_by_name"] == "Sai Kumar"
    confirmed = _ok(await api.post(f"{base}/tickets/{t2['id']}/confirm-closure", json={"confirmed": True}))
    assert confirmed["closure_confirmation"] == "CONFIRMED"
    archived = _ok(await api.post(f"{base}/tickets/{t2['id']}/archive"))
    assert archived["updated"] == 1
    assert _ok(await api.get(f"{base}/tickets"))["total"] == 2
    assert _ok(await api.get(f"{base}/tickets", params={"archived": "only"}))["total"] == 1
    cannot = _ok(await api.post(f"{base}/tickets/{t3['id']}/archive"))
    assert cannot["updated"] == 0 and cannot["skipped"]

    # --- children
    esc = _ok(await api.post(f"{base}/tickets/{t3['id']}/escalate", json={"reason": "Resolution time exceeded"}), 201)
    assert esc["level"] == 1 and esc["status"] == "ESCALATED"
    assert _ok(await api.get(f"{base}/tickets/{t3['id']}"))["escalation_level"] == 1
    approval = _ok(
        await api.post(
            f"{base}/approvals",
            json={"ticket_id": t1["id"], "approval_type": "Deployment", "approver_name": "Ramesh"},
        ),
        201,
    )
    assert approval["status"] == "PENDING" and approval["requested_at"]
    decided = _ok(await api.post(f"{base}/approvals/{approval['id']}/decide", json={"decision": "APPROVED"}))
    assert decided["status"] == "APPROVED" and decided["decided_at"]
    assert (await api.post(f"{base}/approvals/{approval['id']}/decide", json={"decision": "REJECTED"})).status_code == 409
    link = _ok(
        await api.post(
            f"{base}/links",
            json={"ticket_id": t1["id"], "target_type": "PROJECT", "target_title": "Website Redesign"},
        ),
        201,
    )
    assert link["code"] == "LNK-1000"
    job = _ok(
        await api.post(
            f"{base}/jobs",
            json={"ticket_id": t1["id"], "title": "Install", "checklist_total": 6, "checklist_done": 4},
        ),
        201,
    )
    assert job["code"] == "J1000" and job["progress"] == 67
    assert (
        await api.post(f"{base}/jobs", json={"ticket_id": t1["id"], "title": "x", "checklist_total": 1, "checklist_done": 3})
    ).status_code == 422
    sub = _ok(await api.post(f"{base}/subtasks", json={"ticket_id": t1["id"], "title": "Upload"}), 201)
    assert sub["code"] == "TSK-001"
    fb = _ok(
        await api.post(f"{base}/feedback", json={"ticket_id": t1["id"], "rating": 2, "comment": "slow"}),
        201,
    )
    assert fb["followup_status"] == "FOLLOW_UP" and fb["requester_name"] == "Sai Kumar"
    assert (await api.post(f"{base}/comments", json={"ticket_id": str(uuid4()), "body": "x"})).status_code == 404

    # --- recurring
    schedule = _ok(
        await api.post(
            f"{base}/recurring-tickets",
            json={
                "name": "Monthly GST Return Filing",
                "frequency": "MONTHLY",
                "next_run_at": (now - timedelta(days=1)).isoformat(),
                "category": "Compliance",
            },
        ),
        201,
    )
    gen = _ok(await api.post(f"{base}/recurring-tickets/{schedule['id']}/generate"), 201)
    assert gen["ticket_number"] and gen["status"] == "ACTIVE"
    assert datetime.fromisoformat(gen["next_run_at"]) > now
    due = _ok(
        await api.post(
            f"{base}/recurring-tickets",
            json={"name": "One-off audit", "frequency": "ONE_TIME", "next_run_at": (now - timedelta(hours=2)).isoformat()},
        ),
        201,
    )
    run = _ok(await api.post(f"{base}/recurring-tickets/run-due"))
    assert len(run["generated"]) == 1
    assert _ok(await api.get(f"{base}/recurring-tickets/{due['id']}"))["status"] == "INACTIVE"

    # --- catalog
    service = _ok(
        await api.post(
            f"{base}/services",
            json={"name": "Laptop Request", "category": "Hardware", "sla_hours": 48, "fulfillment_team": "IT Support"},
        ),
        201,
    )
    assert service["code"] == "SVC-001"
    request = _ok(
        await api.post(f"{base}/catalog-requests", json={"service_id": service["id"], "service_name": "x", "notes": "need one"}),
        201,
    )
    assert request["ticket_id"] and request["service_name"] == "Laptop Request"
    req_ticket = _ok(await api.get(f"{base}/tickets/{request['ticket_id']}"))
    assert req_ticket["record_kind"] == "REQUEST" and req_ticket["channel"] == "PORTAL" and req_ticket["team"] == "IT Support"
    assert _ok(await api.get(f"{base}/services/{service['id']}"))["request_count"] == 1
    overview_catalog = _ok(await api.get("/api/v1/catalog/overview"))
    assert overview_catalog["total_services"] == 1 and overview_catalog["requests_this_month"] == 1
    assert _ok(await api.get("/api/v1/catalog/owners"))["items"]

    # --- knowledge base
    article = _ok(
        await api.post(f"{base}/kb-articles", json={"title": "How to file GSTR-1", "article_type": "SOP", "category": "Compliance"}),
        201,
    )
    assert article["code"] == "KB-001" and article["author_name"] == "Sai Kumar"
    assert _ok(await api.post(f"{base}/kb-articles/{article['id']}/view"))["views"] == 1
    assert _ok(await api.post(f"{base}/kb-articles/{article['id']}/feedback", json={"helpful": True}))["helpful_yes"] == 1
    _ok(await api.post(f"{base}/knowledge/search-log", json={"term": "GST  Return"}))
    assert _ok(await api.post(f"{base}/knowledge/search-log", json={"term": "gst return"}))["hits"] == 2
    kb = _ok(await api.get(f"{base}/knowledge/overview"))
    assert kb["total"] == 1 and kb["top_searches"][0]["term"] == "gst return"
    listed = _ok(await api.get(f"{base}/kb-articles"))
    assert listed["items"][0]["meta"]["helpful_pct"] == 100

    # --- bulk / merge
    bulk = _ok(await api.post(f"{base}/tickets/bulk", json={"ids": [t1["id"], t3["id"]], "action": "add_tag", "tag": "vip"}))
    assert bulk["updated"] == 2
    assert _ok(await api.get(f"{base}/tickets", params={"tag": "vip"}))["total"] == 2
    bulk = _ok(await api.post(f"{base}/tickets/bulk", json={"ids": [t3["id"]], "action": "priority", "priority": "LOW"}))
    assert bulk["updated"] == 1
    assert (await api.post(f"{base}/tickets/bulk", json={"ids": [t3["id"]], "action": "status"})).status_code == 422
    merged = _ok(await api.post(f"{base}/tickets/merge", json={"target_id": t1["id"], "source_ids": [t3["id"]]}))
    assert merged["id"] == t1["id"]
    assert _ok(await api.get(f"{base}/tickets/{t3['id']}"))["status"] == "MERGED"
    assert (await api.post(f"{base}/tickets/merge", json={"target_id": t1["id"], "source_ids": [t1["id"]]})).status_code == 422

    # --- aggregates
    overview = _ok(await api.get(f"{base}/overview"))
    assert overview["totals"]["total"] >= 3 and len(overview["trend"]) == 30
    assert overview["recent"] and overview["recent"][0]["display_ref"].startswith("#")
    report = _ok(await api.get(f"{base}/reports/summary"))
    assert report["kpis"]["total_tickets"] >= 3 and "csat" in report and len(report["compliance_trend"]) == 30
    cal = _ok(
        await api.get(
            f"{base}/calendar",
            params={"start": (now - timedelta(days=3)).isoformat(), "end": (now + timedelta(days=30)).isoformat()},
        )
    )
    assert cal["kpis"]["total"] >= 1
    board = _ok(await api.get(f"{base}/tickets/board"))
    assert [c["key"] for c in board["columns"]][:3] == ["OPEN", "TRIAGED", "IN_PROGRESS"]
    assert sum(c["count"] for c in board["columns"]) >= 1
    by_priority = _ok(await api.get(f"{base}/tickets/board", params={"group_by": "priority"}))
    assert [c["key"] for c in by_priority["columns"]] == ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    export = await api.get(f"{base}/tickets/export")
    assert export.status_code == 200 and export.headers["content-type"].startswith("text/csv")
    assert export.text.splitlines()[0].startswith("Ticket #,Subject")
    insights = _ok(await api.get(f"{base}/insights/tickets"))
    assert insights["total"] >= 3 and "status" in insights["by"]
    fb_insights = _ok(await api.get(f"{base}/insights/feedback"))
    assert fb_insights["followup"] == 1 and fb_insights["avg_rating"] == 2.0
    assert (await api.get(f"{base}/insights/nope")).status_code == 404
    lookups = _ok(await api.get(f"{base}/lookups"))
    assert any(a["name"] == "Sai Kumar" for a in lookups["agents"]) and "IT Support" in lookups["teams"]
    customers = _ok(await api.post(f"{base}/customers", json={"name": "Sai", "email": f"{world.owner}@Example.TEST"}), 201)
    listed_customers = _ok(await api.get(f"{base}/customers"))
    assert listed_customers["items"][0]["meta"]["total_tickets"] >= 1 and customers["code"] == "REQ-1000"
    teams = _ok(await api.get(f"{base}/teams"))
    assert teams["items"][0]["meta"]["members"] == 1 and teams["items"][0]["meta"]["available"] == 1

    # --- legacy import
    conn = await asyncpg.connect(_dsn())
    try:
        async with conn.transaction():
            await conn.execute("SELECT set_config('app.organization_id', $1, true)", str(world.org_a))
            await conn.execute(
                "INSERT INTO office_service_tickets (id, workspace_id, organization_id, reference_code, title, status, priority, created_by_user_id, version) "
                "VALUES ($1,$2,$3,'TKT-1','Legacy ticket','NEW','URGENT',$4,1)",
                uuid4(), world.ws_office, world.org_a, world.owner,
            )
    finally:
        await conn.close()
    assert _ok(await api.post(f"{base}/tickets/import-office"))["imported"] == 1
    assert _ok(await api.post(f"{base}/tickets/import-office"))["imported"] == 0
    legacy = _ok(await api.get(f"{base}/tickets", params={"q": "Legacy"}))["items"][0]
    assert legacy["priority"] == "CRITICAL" and legacy["status"] == "OPEN"

    # --- SLA risk window (SQL twin of sla.at_risk_threshold) and list filters
    risky = _ok(
        await api.post(
            f"{base}/tickets",
            json={"subject": "Risky", "priority": "LOW", "due_at": (now + timedelta(hours=2)).isoformat(), "team": "Ops"},
        ),
        201,
    )
    conn = await asyncpg.connect(_dsn())
    try:
        async with conn.transaction():
            await conn.execute("SELECT set_config('app.organization_id', $1, true)", str(world.org_a))
            await conn.execute(
                "UPDATE svc_tickets SET created_at = $1 WHERE id = $2", now - timedelta(hours=10), UUID(risky["id"])
            )
    finally:
        await conn.close()
    assert _ok(await api.get(f"{base}/tickets/{risky['id']}"))["sla_state"] == "AT_RISK"
    at_risk = _ok(await api.get(f"{base}/tickets", params={"sla": "at_risk"}))
    assert [row["id"] for row in at_risk["items"]] == [risky["id"]]
    within = _ok(await api.get(f"{base}/tickets", params={"sla": "within"}))
    assert risky["id"] not in [row["id"] for row in within["items"]]
    assert _ok(await api.get(f"{base}/tickets", params={"sla": "paused"}))["total"] == 0
    both = _ok(await api.get(f"{base}/tickets", params={"priority": "LOW,CRITICAL"}))
    assert {row["priority"] for row in both["items"]} <= {"LOW", "CRITICAL"} and both["total"] >= 1
    no_team = _ok(await api.get(f"{base}/tickets", params={"team": "__none__"}))
    assert all(row["team"] in (None, "") for row in no_team["items"])
    assert risky["id"] not in [row["id"] for row in no_team["items"]]
    paused = _ok(await api.post(f"{base}/tickets/{risky['id']}/sla", json={"paused": True}))
    assert paused["sla_state"] == "PAUSED"
    assert _ok(await api.get(f"{base}/tickets", params={"sla": "paused"}))["total"] == 1

    # --- soft delete
    assert (await api.delete(f"{base}/tickets/{t2['id']}")).status_code == 204
    assert (await api.get(f"{base}/tickets/{t2['id']}")).status_code == 404

    # --- tenant isolation + authorization
    other = make_client(engine, world.org_b, world.outsider, "Olly Outsider")
    assert _ok(await other.get(f"{base}/tickets"))["total"] == 0
    assert (await other.get(f"{base}/tickets/{t1['id']}")).status_code == 404
    assert (await other.patch(f"{base}/tickets/{t1['id']}", json={"subject": "hack"})).status_code == 404
    assert (await other.post(f"{base}/tickets", json={"subject": "x", "workspace_id": str(world.ws_office)})).status_code == 404
    assert _ok(await other.get(f"{base}/comments"))["total"] == 0
    first = _ok(await other.post(f"{base}/tickets", json={"subject": "Mine"}), 201)
    assert first["number"] == 1001  # numbering is per organization
    member = make_client(engine, world.org_a, world.member, "Mia Member")
    assert (await member.get(f"{base}/tickets")).status_code == 403
    assert (await member.post(f"{base}/tickets", json={"subject": "x"})).status_code == 403
    for client in (api, other, member):
        await client.aclose()
