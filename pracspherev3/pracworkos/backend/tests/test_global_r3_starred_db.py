"""Starred sub-screens (Round 3, global_r3_starred_0001) end to end against a disposable PostgreSQL.

Runs only when ``PRACWORKOS_TEST_DATABASE_URL`` points at a throwaway database migrated to
``global_r3_starred_0001`` or later.  The test creates its own organizations / users / workspace / records
with fresh ids and never touches other data.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import pytest
import pytest_asyncio

from app.shared.testing import requires_database
from tests.test_global_extras_db import _dsn, client, engine, ok  # noqa: F401 - shared fixtures / helpers

pytestmark = [requires_database, pytest.mark.asyncio]


class World:
    def __init__(self) -> None:
        self.org, self.other_org = uuid4(), uuid4()
        self.owner, self.outsider = uuid4(), uuid4()
        self.ws = uuid4()
        self.client_id, self.project, self.task, self.late_task = uuid4(), uuid4(), uuid4(), uuid4()
        self.stars: dict[str, UUID] = {"client": uuid4(), "project": uuid4(), "task": uuid4(), "late": uuid4()}


@pytest_asyncio.fixture
async def world() -> Any:
    w = World()
    conn = await asyncpg.connect(_dsn())
    try:
        for uid, name in ((w.owner, "Sai Kumar"), (w.outsider, "Olly Outsider")):
            await conn.execute(
                "INSERT INTO users (id,email,email_normalized,display_name,status,version) VALUES ($1,$2,$2,$3,'ACTIVE',1)",
                uid, f"{uid}@example.test", name,
            )
        for org, owner in ((w.org, w.owner), (w.other_org, w.outsider)):
            await conn.execute(
                "INSERT INTO organizations (id,slug,name,kind,status,created_by_user_id,version) VALUES ($1,$2,$2,'TEAM','ACTIVE',$3,1)",
                org, f"st-{org.hex[:10]}", owner,
            )
            await conn.execute("UPDATE users SET primary_organization_id=$1 WHERE id=$2", org, owner)
            await conn.execute(
                "INSERT INTO organization_memberships (id,organization_id,user_id,status,is_owner,version) VALUES ($1,$2,$3,'ACTIVE',true,1)",
                uuid4(), org, owner,
            )
            await conn.execute(
                "INSERT INTO role_assignments (id, organization_id, principal_type, principal_id, role_id, scope_type, scope_id, version) "
                "SELECT $1, $2, 'USER', $3, id, 'ORGANIZATION', $2, 1 FROM roles WHERE key='organization_owner'",
                uuid4(), org, owner,
            )
        await conn.execute(
            "INSERT INTO workspaces (id,organization_id,name,slug,workspace_type,status,owner_user_id,version) "
            "VALUES ($1,$2,'Office',$3,'OFFICE','ACTIVE',$4,1)",
            w.ws, w.org, f"office-{w.ws.hex[:8]}", w.owner,
        )
        role, membership = uuid4(), uuid4()
        await conn.execute(
            "INSERT INTO roles (id,key,name,description,scope,grants_all_workspace_permissions,status,version) "
            "VALUES ($1,$2,'Starred test owner','test','WORKSPACE',true,'ACTIVE',1)",
            role, f"starred_owner_{role.hex[:10]}",
        )
        await conn.execute(
            "INSERT INTO memberships (id, workspace_id, organization_id, user_id, status, version) VALUES ($1,$2,$3,$4,'ACTIVE',1)",
            membership, w.ws, w.org, w.owner,
        )
        await conn.execute("INSERT INTO membership_roles (membership_id, role_id) VALUES ($1,$2)", membership, role)
        now = datetime.now(UTC)
        await conn.execute(
            "INSERT INTO office_clients (id, organization_id, workspace_id, reference_code, name, company_name, phone, created_by_user_id)"
            " VALUES ($1,$2,$3,'CL-1','ABC Traders','ABC Traders Pvt Ltd','+91 98765 43210',$4)",
            w.client_id, w.org, w.ws, w.owner,
        )
        await conn.execute(
            "INSERT INTO office_projects (id, organization_id, workspace_id, reference_code, name, status, client_id, owner_user_id, created_by_user_id, end_date)"
            " VALUES ($1,$2,$3,'PRJ-1','Website Redesign','ACTIVE',$4,$5,$5,$6)",
            w.project, w.org, w.ws, w.client_id, w.owner, (now + timedelta(days=60)).date(),
        )
        for tid, ref, title, prio, due in (
            (w.task, "TSK-1", "Prepare FSSAI renewal", "HIGH", now + timedelta(days=2)),
            (w.late_task, "TSK-2", "File GSTR-3B", "NORMAL", now - timedelta(days=3)),
        ):
            await conn.execute(
                "INSERT INTO office_tasks (id, organization_id, workspace_id, reference_code, title, status, priority, project_id,"
                " assigned_to_user_id, created_by_user_id, due_at) VALUES ($1,$2,$3,$4,$5,'TODO',$6,$7,$8,$8,$9)",
                tid, w.org, w.ws, ref, title, prio, w.project, w.owner, due,
            )
        for key, rtype, rid in (
            ("client", "office.client", w.client_id),
            ("project", "office.project", w.project),
            ("task", "office.task", w.task),
            ("late", "office.task", w.late_task),
        ):
            await conn.execute(
                "INSERT INTO global_starred_records (id, user_id, record_type, record_id, tags) VALUES ($1,$2,$3,$4,'[\"GST\"]'::jsonb)",
                w.stars[key], w.owner, rtype, rid,
            )
    finally:
        await conn.close()
    yield w


async def test_starred_center_flow(world: World, engine) -> None:  # noqa: F811 - pytest fixture
    from app.modules.office_core.integrations import register_office_global_productivity

    register_office_global_productivity()  # office.client resolver (the app registers it at startup)
    api = client(engine, world.org, world.owner, "Sai Kumar")
    base = "/api/v1/global/starred-center"

    snap = ok(await api.get(base))
    by_star = {UUID(i["star_id"]): i for i in snap["items"]}
    assert set(by_star) == set(world.stars.values()), {k: v in by_star for k, v in world.stars.items()}
    assert by_star[world.stars["client"]]["category"] == "client"
    assert by_star[world.stars["client"]]["extra"]["open_work"] == {"projects": 1, "tasks": 2, "tickets": 0, "jobs": 0}
    assert by_star[world.stars["task"]]["due_state"] == "due_soon"
    assert by_star[world.stars["late"]]["due_state"] == "overdue"
    assert by_star[world.stars["task"]]["owner_name"] == "Sai Kumar"
    assert snap["settings"]["default_sort"] == "recent"
    assert snap["archived"] == []

    # archive -> leaves the active views (here and /shell/starred), shows under archived with the previous priority
    ok(await api.post(f"{base}/stars/{world.stars['task']}/archive"))
    snap = ok(await api.get(base))
    assert world.stars["task"] not in {UUID(i["star_id"]) for i in snap["items"]}
    archived = snap["archived"]
    assert [UUID(a["star_id"]) for a in archived] == [world.stars["task"]]
    assert archived[0]["previous_priority"] == "HIGH" and archived[0]["expiring_soon"] is False
    shell = ok(await api.get("/api/v1/shell/starred"))
    assert world.stars["task"] not in {UUID(i["star_id"]) for i in shell["items"]}
    assert {"starred", "archived"} <= {a["type"] for a in snap["activity"]}

    # another organization's owner sees none of it and cannot touch the star
    other = client(engine, world.other_org, world.outsider, "Olly Outsider")
    assert ok(await other.get(base))["items"] == []
    ok(await other.post(f"{base}/stars/{world.stars['task']}/restore"), 404)

    # restore
    ok(await api.post(f"{base}/stars/{world.stars['task']}/restore"))
    ok(await api.post(f"{base}/stars/{world.stars['task']}/restore"), 404)
    snap = ok(await api.get(base))
    assert world.stars["task"] in {UUID(i["star_id"]) for i in snap["items"]}
    assert "restored" in {a["type"] for a in snap["activity"]}

    # settings: save, validate, reset
    saved = ok(await api.put(f"{base}/settings", json={**snap["settings"], "density": "compact", "retention_months": 6}))
    assert saved["density"] == "compact"
    ok(await api.put(f"{base}/settings", json={"density": "huge"}), 422)
    assert ok(await api.get(f"{base}/settings"))["retention_months"] == 6
    assert ok(await api.delete(f"{base}/settings"))["density"] == "comfortable"

    # clear archive deletes the archived star rows only
    ok(await api.post(f"{base}/stars/{world.stars['late']}/archive"))
    assert ok(await api.post(f"{base}/archive/clear", json={}))["removed"] == 1
    snap = ok(await api.get(base))
    assert snap["archived"] == [] and len(snap["items"]) == 3

    conn = await asyncpg.connect(_dsn())
    try:
        events = await conn.fetch(
            "SELECT event_type FROM security_audit_events WHERE actor_user_id=$1 AND event_type LIKE 'global.starred.%'", world.owner
        )
    finally:
        await conn.close()
    assert {"global.starred.archived", "global.starred.restored", "global.starred.settings_updated",
            "global.starred.archive_cleared"} <= {e["event_type"] for e in events}
