"""Active-organization scoping of the shell, global pages and workspace list (org-scope fix 2026-10-25).

A user in two organizations (a personal INDIVIDUAL org and a TEAM org) must only see the ACTIVE
organization's workspaces, Home counts and lists; switching the active organization changes that;
and no request ever shows an organization the user is not a member of.

Runs only when ``PRACWORKOS_TEST_DATABASE_URL`` points at a throwaway database migrated to the
current heads. The test creates its own organizations / users / workspaces with fresh ids and
never touches other data. The principal dependency is replaced by one that runs the real
``_bind_principal_tenant`` (X-Organization-ID hint, membership check, active organization).
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import date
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

from app.core.dependencies import get_db_session
from app.core.exception_handlers import install_exception_handlers
from app.core.resources import _apply_tenant_settings
from app.modules.global_productivity.router import router as global_router
from app.modules.identity_access.permissions import (
    Principal,
    _bind_principal_tenant,
    get_current_principal,
)
from app.modules.identity_access.repository import IdentityAccessRepository
from app.modules.identity_access.router import router as identity_router
from app.modules.shell_screens.router import router as shell_router
from app.shared.testing import requires_database

pytestmark = [requires_database, pytest.mark.asyncio]

DB_URL = os.getenv("PRACWORKOS_TEST_DATABASE_URL", "")
DAY = "2026-10-25"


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


class World:
    def __init__(self) -> None:
        self.team, self.personal, self.foreign = uuid4(), uuid4(), uuid4()
        self.sai, self.outsider = uuid4(), uuid4()
        self.ws_team, self.ws_personal, self.ws_foreign = uuid4(), uuid4(), uuid4()
        self.role = uuid4()
        self.project = {k: uuid4() for k in ("team", "personal", "foreign")}
        self.task = {k: uuid4() for k in ("team", "personal", "foreign")}
        self.inbox = {k: uuid4() for k in ("team", "personal", "foreign")}
        self.notification = {k: uuid4() for k in ("team", "personal", "foreign")}

    def org(self, key: str) -> UUID:
        return {"team": self.team, "personal": self.personal, "foreign": self.foreign}[key]

    def ws(self, key: str) -> UUID:
        return {"team": self.ws_team, "personal": self.ws_personal, "foreign": self.ws_foreign}[key]


@pytest_asyncio.fixture
async def world() -> AsyncIterator[World]:
    w = World()
    conn = await asyncpg.connect(_dsn())
    try:
        for uid, name in ((w.sai, "Sai Kumar"), (w.outsider, "Olly Outsider")):
            await conn.execute(
                "INSERT INTO users (id,email,email_normalized,display_name,status,version) VALUES ($1,$2,$2,$3,'ACTIVE',1)",
                uid, f"{uid}@example.test", name,
            )
        for org, kind, name, owner in (
            (w.team, "TEAM", "Prac Solutions", w.sai),
            (w.personal, "INDIVIDUAL", "Sai Kumar", w.sai),
            (w.foreign, "TEAM", "Foreign Co", w.outsider),
        ):
            await conn.execute(
                "INSERT INTO organizations (id,slug,name,kind,status,created_by_user_id,version) "
                "VALUES ($1,$2,$3,$4,'ACTIVE',$5,1)",
                org, f"os-{org.hex[:12]}", name, kind, owner,
            )
        await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id=$2", w.team, w.sai)
        await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id=$2", w.foreign, w.outsider)
        await conn.execute(
            "INSERT INTO roles (id,key,name,description,scope,grants_all_workspace_permissions,status,version) "
            "VALUES ($1,$2,'Org scope test owner','test','WORKSPACE',true,'ACTIVE',1)",
            w.role, f"orgscope_owner_{w.role.hex[:10]}",
        )
        for org, user in ((w.team, w.sai), (w.personal, w.sai), (w.foreign, w.outsider)):
            await conn.execute(
                "INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version) "
                "VALUES ($1,$2,$3,'ACTIVE',true,1)",
                uuid4(), org, user,
            )
        for key, user in (("team", w.sai), ("personal", w.sai), ("foreign", w.outsider)):
            org, ws = w.org(key), w.ws(key)
            await conn.execute(
                "INSERT INTO workspaces (id,organization_id,name,slug,workspace_type,status,owner_user_id,version) "
                "VALUES ($1,$2,'Office',$3,'OFFICE','ACTIVE',$4,1)",
                ws, org, f"office-{ws.hex[:8]}", user,
            )
            membership = uuid4()
            await conn.execute(
                "INSERT INTO memberships (id, workspace_id, organization_id, user_id, status, version) "
                "VALUES ($1,$2,$3,$4,'ACTIVE',1)",
                membership, ws, org, user,
            )
            await conn.execute(
                "INSERT INTO membership_roles (membership_id, role_id) VALUES ($1,$2)", membership, w.role
            )
            await conn.execute(
                "INSERT INTO office_projects (id, organization_id, workspace_id, reference_code, name, status, created_by_user_id, version)"
                " VALUES ($1,$2,$3,$4,$5,'ACTIVE',$6,1)",
                w.project[key], org, ws, f"PRJ-{key[:3].upper()}{w.project[key].hex[:6]}", f"{key} scope project", user,
            )
            await conn.execute(
                "INSERT INTO office_tasks (id, organization_id, workspace_id, reference_code, title, status, priority,"
                " assigned_to_user_id, due_at, created_by_user_id, version)"
                " VALUES ($1,$2,$3,$4,$5,'TODO','NORMAL',$6,$7::date + time '10:00',$6,1)",
                w.task[key], org, ws, f"TSK-{key[:3].upper()}{w.task[key].hex[:6]}", f"{key} scope task", user,
                date(2026, 10, 25),
            )
            await conn.execute(
                "INSERT INTO global_inbox_items (id, organization_id, user_id, workspace_id, title, status, priority, source_type,"
                " metadata_json, version) VALUES ($1,$2,$3,NULL,$4,'OPEN','NORMAL','note','{}'::jsonb,1)",
                w.inbox[key], org, user, f"{key} scope inbox",
            )
            await conn.execute(
                "INSERT INTO global_notifications (id, organization_id, user_id, workspace_id, notification_type, title, priority, version)"
                " VALUES ($1,$2,$3,$4,'task.assigned',$5,'INFO',1)",
                w.notification[key], org, user, ws, f"{key} scope notification",
            )
        # Sai stars the personal task; it must only show while the personal org is active.
        await conn.execute(
            "INSERT INTO global_starred_records (id, user_id, record_type, record_id) VALUES ($1,$2,'office.task',$3)",
            uuid4(), w.sai, w.task["personal"],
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


def client(engine, user: UUID, organization_hint: UUID | None = None) -> httpx.AsyncClient:
    app = FastAPI()
    install_exception_handlers(app)
    for router in (identity_router, global_router, shell_router):
        app.include_router(router, prefix="/api/v1")
    maker = async_sessionmaker(engine, class_=TenantSession, expire_on_commit=False)

    async def session() -> AsyncIterator[AsyncSession]:
        async with maker() as db:
            yield db

    async def principal(request: Request) -> Principal:
        # The real tenant binding of get_current_principal (hint + membership + active org).
        async with maker() as auth_session:
            await _bind_principal_tenant(
                request=request,
                session=auth_session,
                repository=IdentityAccessRepository(auth_session),
                user_id=user,
            )
        return Principal(user_id=user, email=f"{user}@example.test", display_name="Sai Kumar")

    app.dependency_overrides[get_db_session] = session
    app.dependency_overrides[get_current_principal] = principal
    headers = {"X-Organization-ID": str(organization_hint)} if organization_hint else {}
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=headers)


def ok(response: httpx.Response, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json() if response.content else None


async def snapshot(api: httpx.AsyncClient) -> dict[str, Any]:
    """Everything the shell shows, flattened to ids/strings for assertions."""
    home = ok(await api.get("/api/v1/shell/home", params={"day": DAY}))
    my_work = ok(await api.get("/api/v1/shell/my-work", params={"day": DAY, "limit": 100}))
    today = ok(await api.get("/api/v1/shell/today", params={"day": DAY}))
    calendar = ok(
        await api.get(
            "/api/v1/shell/calendar",
            params={"day": DAY, "start_at": "2026-10-01T00:00:00Z", "end_at": "2026-11-30T00:00:00Z"},
        )
    )
    starred = ok(await api.get("/api/v1/shell/starred"))
    candidates = ok(await api.get("/api/v1/shell/starred/candidates", params={"q": "scope"}))
    notifications = ok(await api.get("/api/v1/shell/notifications", params={"day": DAY}))
    inbox = ok(await api.get("/api/v1/global/inbox"))
    inbox_counts = ok(await api.get("/api/v1/global/inbox/counts"))
    global_notifications = ok(await api.get("/api/v1/global/notifications"))
    global_my_work = ok(await api.get("/api/v1/global/my-work"))
    workspaces = ok(await api.get("/api/v1/identity/workspaces"))
    me = ok(await api.get("/api/v1/identity/me"))
    return {
        "home": home,
        "home_ws": {str(w["workspace_id"]) for w in home["by_workspace"]},
        "all_text": str([home, my_work, today, calendar, starred, candidates, notifications, inbox,
                         global_notifications, global_my_work]),
        "inbox_ids": {i["id"] for i in inbox},
        "inbox_all": inbox_counts["all"],
        "notification_titles": {n["title"] for n in notifications["items"]} if "items" in notifications else None,
        "unread": notifications.get("unread_total"),
        "starred_ids": {i["id"] for i in starred.get("items", [])},
        "workspace_ids": {w["id"] for w in workspaces},
        "me": me,
    }


async def test_active_organization_scopes_everything_and_switching_changes_it(world: World, engine) -> None:
    w = world
    team = await snapshot(client(engine, w.sai))  # primary organization = team

    assert team["me"]["active_organization_id"] == str(w.team)
    assert {o["id"] for o in team["me"]["organizations"]} == {str(w.team), str(w.personal)}
    assert {ws["id"] for ws in team["me"]["workspaces"]} == {str(w.ws_team)}
    assert team["workspace_ids"] == {str(w.ws_team)}
    assert team["home_ws"] == {str(w.ws_team)}
    assert team["home"]["stats"]["projects"]["total"] == 1
    assert team["home"]["stats"]["todos"]["total"] == 1
    assert "team scope task" in team["all_text"] and "team scope project" in team["all_text"]
    for key in ("personal", "foreign"):
        assert f"{key} scope" not in team["all_text"], key
        assert str(w.ws(key)) not in team["all_text"], key
    assert team["inbox_ids"] == {str(w.inbox["team"])}
    assert team["inbox_all"] == 1
    assert team["unread"] == 1
    assert team["starred_ids"] == set()

    # The X-Organization-ID hint selects the other member organization for one request.
    hinted = await snapshot(client(engine, w.sai, organization_hint=w.personal))
    assert hinted["me"]["active_organization_id"] == str(w.personal)
    assert hinted["workspace_ids"] == {str(w.ws_personal)}
    assert hinted["home"]["stats"]["projects"]["total"] == 1
    assert "personal scope task" in hinted["all_text"]
    assert "team scope" not in hinted["all_text"] and "foreign scope" not in hinted["all_text"]
    assert hinted["inbox_ids"] == {str(w.inbox["personal"])}
    assert hinted["starred_ids"] == {str(w.task["personal"])}

    # Switching the stored active organization changes every list without a header.
    api = client(engine, w.sai)
    ok(await api.post("/api/v1/identity/me/active-organization", json={"organization_id": str(w.personal)}), 204)
    switched = await snapshot(client(engine, w.sai))
    assert switched["me"]["active_organization_id"] == str(w.personal)
    assert switched["workspace_ids"] == {str(w.ws_personal)}
    assert switched["inbox_ids"] == {str(w.inbox["personal"])}
    assert "personal scope project" in switched["all_text"]
    assert "team scope" not in switched["all_text"] and "foreign scope" not in switched["all_text"]

    # An explicit organization filter on /identity/workspaces works for member orgs only.
    listed = ok(await api.get("/api/v1/identity/workspaces", params={"organization_id": str(w.team)}))
    assert {x["id"] for x in listed} == {str(w.ws_team)}

    # Back to the team organization.
    ok(await api.post("/api/v1/identity/me/active-organization", json={"organization_id": str(w.team)}), 204)
    assert ok(await client(engine, w.sai).get("/api/v1/identity/me"))["active_organization_id"] == str(w.team)


async def test_user_never_reaches_an_organization_they_are_not_a_member_of(world: World, engine) -> None:
    w = world
    api = client(engine, w.sai)

    # Cannot make it active, cannot hint it, cannot list its workspaces.
    denied = await api.post("/api/v1/identity/me/active-organization", json={"organization_id": str(w.foreign)})
    assert denied.status_code == 403
    hinted = await client(engine, w.sai, organization_hint=w.foreign).get("/api/v1/shell/home", params={"day": DAY})
    assert hinted.status_code == 400 and "ORGANIZATION_CONTEXT_MISMATCH" in hinted.text
    listed = await api.get("/api/v1/identity/workspaces", params={"organization_id": str(w.foreign)})
    assert listed.status_code == 403

    # Neither org of Sai's ever shows the foreign org's records.
    for org in (w.team, w.personal):
        view = await snapshot(client(engine, w.sai, organization_hint=org))
        assert "foreign scope" not in view["all_text"]
        assert str(w.ws_foreign) not in view["all_text"]
        assert str(w.foreign) not in str(view["me"])
        assert str(w.ws_foreign) not in view["workspace_ids"]

    # And the outsider sees only their own organization.
    olly = await snapshot(client(engine, w.outsider))
    assert olly["workspace_ids"] == {str(w.ws_foreign)}
    assert "team scope" not in olly["all_text"] and "personal scope" not in olly["all_text"]
