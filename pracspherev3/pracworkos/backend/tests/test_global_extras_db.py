"""Global pages extras end to end against a disposable PostgreSQL (global_extras_0001).

Runs only when ``PRACWORKOS_TEST_DATABASE_URL`` points at a throwaway database migrated to
``global_extras_0001`` or later.  The test creates its own organization / users / workspace with
fresh ids and never touches other data.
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
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from app.core.dependencies import get_db_session
from app.core.exception_handlers import install_exception_handlers
from app.core.request_context import bind_tenant_context, reset_tenant_context
from app.core.resources import _apply_tenant_settings
from app.core.tenant_scope import apply_session_tenant, worker_tenant_scope
from app.modules.global_productivity.extras import send_due_calendar_reminders
from app.modules.global_productivity.router import router as global_router
from app.modules.identity_access.permissions import Principal, get_current_principal
from app.modules.shell_screens import service as shell_service
from app.modules.shell_screens.router import router as shell_router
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


async def admin_column(sql: str, *args: Any) -> list[Any]:
    conn = await asyncpg.connect(_dsn())
    try:
        return [row[0] for row in await conn.fetch(sql, *args)]
    finally:
        await conn.close()


class World:
    def __init__(self) -> None:
        self.org, self.other_org = uuid4(), uuid4()
        self.owner, self.member, self.outsider = uuid4(), uuid4(), uuid4()
        self.ws = uuid4()
        self.item, self.other_item = uuid4(), uuid4()
        self.meeting, self.event = uuid4(), uuid4()
        self.document = uuid4()


@pytest_asyncio.fixture
async def world() -> AsyncIterator[World]:
    w = World()
    conn = await asyncpg.connect(_dsn())
    try:
        for uid, name in ((w.owner, "Sai Kumar"), (w.member, "Anitha Reddy"), (w.outsider, "Olly Outsider")):
            await conn.execute(
                "INSERT INTO users (id,email,email_normalized,display_name,status,version) VALUES ($1,$2,$2,$3,'ACTIVE',1)",
                uid, f"{uid}@example.test", name,
            )
        for org, owner in ((w.org, w.owner), (w.other_org, w.outsider)):
            await conn.execute(
                "INSERT INTO organizations (id,slug,name,kind,status,created_by_user_id,version) "
                "VALUES ($1,$2,$2,'TEAM','ACTIVE',$3,1)",
                org, f"gx-{org.hex[:10]}", owner,
            )
        await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id IN ($2,$3)", w.org, w.owner, w.member)
        await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id=$2", w.other_org, w.outsider)
        await conn.execute(
            "INSERT INTO workspaces (id,organization_id,name,slug,workspace_type,status,owner_user_id,version) "
            "VALUES ($1,$2,'Office',$3,'OFFICE','ACTIVE',$4,1)",
            w.ws, w.org, f"office-{w.ws.hex[:8]}", w.owner,
        )
        for org, user, owner in ((w.org, w.owner, True), (w.org, w.member, False), (w.other_org, w.outsider, True)):
            await conn.execute(
                "INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version) VALUES ($1,$2,$3,'ACTIVE',$4,1)",
                uuid4(), org, user, owner,
            )
            await conn.execute(
                "INSERT INTO role_assignments (id, organization_id, principal_type, principal_id, role_id, scope_type, scope_id, version) "
                "SELECT $1, $2, 'USER', $3, id, 'ORGANIZATION', $2, 1 FROM roles WHERE key=$4",
                uuid4(), org, user, "organization_owner" if owner else "organization_member",
            )
        for user in (w.owner, w.member):
            await conn.execute(
                "INSERT INTO memberships (id, workspace_id, organization_id, user_id, status, version) VALUES ($1,$2,$3,$4,'ACTIVE',1)",
                uuid4(), w.ws, w.org, user,
            )
        now = datetime.now(UTC)
        for iid, org, user, title in (
            (w.item, w.org, w.owner, "Client shared documents for GST revocation"),
            (w.other_item, w.other_org, w.outsider, "Other tenant item"),
        ):
            await conn.execute(
                "INSERT INTO global_inbox_items (id, organization_id, user_id, workspace_id, title, body, status, priority, source_type,"
                " sender_name, sender_email, sender_channel, metadata_json, version, created_at, updated_at)"
                " VALUES ($1,$2,$3,NULL,$4,'Please find the GST documents','OPEN','NORMAL','email','Rahul Mehta','rahul@example.test',"
                "'email','{\"tags\": [\"GST\"], \"triage\": true}'::jsonb,1,$5,$5)",
                iid, org, user, title, now,
            )
        await conn.execute(
            "INSERT INTO office_meetings (id, organization_id, workspace_id, title, starts_at, ends_at, timezone, status, organizer_user_id, version, created_at, updated_at)"
            " VALUES ($1,$2,$3,'Follow up with GST officer',$4,$5,'UTC','SCHEDULED',$6,1,now(),now())",
            w.meeting, w.org, w.ws, now + timedelta(minutes=5), now + timedelta(minutes=65), w.owner,
        )
        await conn.execute(
            "INSERT INTO documents (id, organization_id, workspace_id, title, status, classification, created_by_user_id, legal_hold, metadata_json, version, created_at, updated_at)"
            " VALUES ($1,$2,$3,'Board Resolution.pdf','ACTIVE','STANDARD',$4,false,'{}'::jsonb,1,now(),now())",
            w.document, w.org, w.ws, w.owner,
        )
    finally:
        await conn.close()
    yield w


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(_app_dsn().replace("postgresql://", "postgresql+asyncpg://"))
    yield eng
    await eng.dispose()


class TenantSyncSession(Session):
    """Like the app's session factory: every transaction gets the tenant GUC of the bound context."""


event.listen(TenantSyncSession, "after_begin", _apply_tenant_settings)


class TenantSession(AsyncSession):
    sync_session_class = TenantSyncSession


def client(engine, org: UUID, user: UUID, name: str) -> httpx.AsyncClient:
    app = FastAPI()
    install_exception_handlers(app)
    app.include_router(global_router, prefix="/api/v1")
    app.include_router(shell_router, prefix="/api/v1")
    maker = async_sessionmaker(engine, class_=TenantSession, expire_on_commit=False)

    async def session() -> AsyncIterator[AsyncSession]:
        async with maker() as db:
            yield db

    async def principal() -> Principal:
        return Principal(user_id=user, email=f"{user}@example.test", display_name=name)

    app.dependency_overrides[get_db_session] = session
    app.dependency_overrides[get_current_principal] = principal

    @app.middleware("http")
    async def inject_org(request, call_next):  # noqa: ANN001
        # what get_current_principal does for the active organization
        request.state.organization_id = org
        tokens = bind_tenant_context(organization_id=org, workspace_id=None, principal_id=user)
        try:
            return await call_next(request)
        finally:
            reset_tenant_context(tokens)

    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def ok(response: httpx.Response, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json() if response.content else None


async def test_inbox_extras(world: World, engine) -> None:
    api = client(engine, world.org, world.owner, "Sai Kumar")
    base = f"/api/v1/global/inbox/{world.item}"

    people = ok(await api.get("/api/v1/global/people"))
    assert {p["name"] for p in people} == {"Sai Kumar", "Anitha Reddy"}

    # comments
    c = ok(await api.post(f"{base}/comments", json={"body": "  Checked the documents  "}), 201)
    assert c["body"] == "Checked the documents" and c["author_name"] == "Sai Kumar" and c["can_delete"]
    assert len(ok(await api.get(f"{base}/comments"))) == 1

    # attachments (document uploaded through Files & Documents beforehand)
    a = ok(await api.post(f"{base}/attachments", json={"document_id": str(world.document), "workspace_id": str(world.ws)}), 201)
    assert a["file_name"] == "Board Resolution.pdf"
    assert a["download_path"] == f"/files-documents/workspaces/{world.ws}/documents/{world.document}/download"
    missing = await api.post(f"{base}/attachments", json={"document_id": str(uuid4()), "workspace_id": str(world.ws)})
    assert missing.status_code == 404

    # assignee: must be an organization member; the assignee then sees the item
    bad = await api.patch(base.replace(f"/{world.item}", f"/{world.item}"), json={"assignee_user_id": str(world.outsider)})
    assert bad.status_code == 422
    item = ok(await api.patch(base, json={"assignee_user_id": str(world.member)}))
    assert item["assignee_user_id"] == str(world.member)

    listed = ok(await api.get("/api/v1/global/inbox", params={"status": "OPEN"}))
    mine = next(i for i in listed if i["id"] == str(world.item))
    assert mine["sender_name"] == "Rahul Mehta" and mine["sender_email"] == "rahul@example.test"
    assert mine["assignee_name"] == "Anitha Reddy"
    assert mine["attachment_count"] == 1 and mine["comment_count"] == 1
    assert mine["suggestion"]["category"] == "GST Compliance" and mine["suggestion"]["target"] == "ticket"
    assert all(i["id"] != str(world.other_item) for i in listed)

    anitha = client(engine, world.org, world.member, "Anitha Reddy")
    assert any(i["id"] == str(world.item) for i in ok(await anitha.get("/api/v1/global/inbox")))
    # only the author deletes a comment
    assert (await anitha.delete(f"{base}/comments/{c['id']}")).status_code == 403
    ok(await api.delete(f"{base}/comments/{c['id']}"), 204)
    ok(await api.delete(f"{base}/attachments/{a['id']}"), 204)
    assert ok(await api.get(f"{base}/attachments")) == []

    dismissed = ok(await api.patch(base, json={"suggestion_dismissed": True}))
    assert dismissed["suggestion"] is None and dismissed["suggestion_dismissed_at"]

    # other tenant cannot reach the item
    olly = client(engine, world.other_org, world.outsider, "Olly")
    assert (await olly.get(f"{base}/comments")).status_code == 404

    # Verified through the owner connection: the app connection (runtime role) sees no rows without a GUC.
    audits = await admin_column("SELECT event_type FROM security_audit_events WHERE actor_user_id = $1", world.owner)
    assert {"global.inbox.comment_added", "global.inbox.attachment_added", "global.inbox.assigned"} <= set(audits)


async def test_calendar_extras_and_reminder_delivery(world: World, engine) -> None:
    api = client(engine, world.org, world.owner, "Sai Kumar")
    gst = ok(await api.post("/api/v1/global/calendar/labels", json={"name": "GST", "color": "#3b82f6"}), 201)
    comp = ok(await api.post("/api/v1/global/calendar/labels", json={"name": "Compliance", "color": "#8b5cf6"}), 201)
    assert (await api.post("/api/v1/global/calendar/labels", json={"name": "gst", "color": "#000000"})).status_code == 409

    entry = f"/api/v1/global/calendar/entries/office.meeting/{world.meeting}"
    saved = ok(await api.put(f"{entry}/prefs", json={"reminder_minutes": 10, "label_ids": [gst["id"], comp["id"]]}))
    assert saved["reminder_minutes"] == 10 and [l["name"] for l in saved["labels"]] == ["GST", "Compliance"]

    people = ok(await api.post(f"{entry}/participants", json={"user_id": str(world.member)}), 201)
    people = ok(await api.post(f"{entry}/participants", json={"email": "officer@gst.example.test", "name": "GST Officer"}), 201)
    assert [p["role"] for p in people] == ["organizer", "attendee", "attendee"]
    assert {p["name"] for p in people} == {"Sai Kumar", "Anitha Reddy", "GST Officer"}
    bad = await api.post(f"{entry}/participants", json={"email": "not-an-email"})
    assert bad.status_code == 422

    details = ok(await api.get(entry))
    assert details["can_manage_participants"] is True and len(details["participants"]) == 3

    # a participant (not organizer) cannot remove people without office.meeting.manage
    anitha = client(engine, world.org, world.member, "Anitha Reddy")
    guest = next(p for p in people if p["email"])
    assert (await anitha.delete(f"{entry}/participants/{guest['id']}")).status_code == 403
    people = ok(await api.delete(f"{entry}/participants/{guest['id']}"))
    assert len(people) == 2

    # the reminder handler delivers once, 10 minutes before the start
    maker = async_sessionmaker(engine, expire_on_commit=False)
    sent = again = 0
    with worker_tenant_scope(organization_id=world.org):  # as work_automation.runner does
        async with maker() as session:
            async with session.begin():
                await apply_session_tenant(session, organization_id=world.org)
                sent = await send_due_calendar_reminders(session, world.org, datetime.now(UTC))
            async with session.begin():
                await apply_session_tenant(session, organization_id=world.org)
                again = await send_due_calendar_reminders(session, world.org, datetime.now(UTC))
    assert sent == 1 and again == 0
    titles = await admin_column(
        "SELECT title FROM global_notifications WHERE user_id = $1 AND notification_type = 'reminder.calendar'",
        world.owner,
    )
    assert titles == ["Reminder: Follow up with GST officer"]


async def test_star_tags_and_recent_activity_actor(world: World, engine) -> None:
    api = client(engine, world.org, world.owner, "Sai Kumar")
    star_id = uuid4()
    conn = await asyncpg.connect(_dsn())
    try:
        await conn.execute(
            "INSERT INTO global_starred_records (id, user_id, record_type, record_id, created_at, updated_at) VALUES ($1,$2,'global.inbox_item',$3,now(),now())",
            star_id, world.owner, world.item,
        )
        await conn.execute(
            "INSERT INTO office_activity_events (id, organization_id, workspace_id, event_type, actor_user_id, summary, metadata, occurred_at, created_at, updated_at)"
            " VALUES ($1,$2,$3,'office.service_ticket.updated',$4,'Anitha Reddy updated a ticket','{}'::jsonb,now(),now(),now())",
            uuid4(), world.org, world.ws, world.member,
        )
    finally:
        await conn.close()
    tags = ok(await api.patch(f"/api/v1/global/starred/{star_id}/tags", json={"tags": ["#GST", "Renewal", "gst"]}))
    assert tags["tags"] == ["GST", "Renewal"]
    assert (await api.patch(f"/api/v1/global/starred/{uuid4()}/tags", json={"tags": []})).status_code == 404

    maker = async_sessionmaker(engine, expire_on_commit=False)
    # A request reads the shell with the active organization's GUC bound (RLS applies).
    async with maker() as session:
        await apply_session_tenant(session, organization_id=world.org)
        ctx = shell_service.Ctx(session=session, user_id=world.owner, ws={world.ws: {"name": "Office", "type": "OFFICE"}},
                                visible={"task": {world.ws}, "job": set(), "ticket": set(), "project": set()})
        activity = await shell_service.recent_activity(ctx)
    assert activity[0]["actor_name"] == "Anitha Reddy"
    assert activity[0]["phrase"] == "updated a ticket" and activity[0]["is_me"] is False
    assert activity[0]["workspace_name"] == "Office"
