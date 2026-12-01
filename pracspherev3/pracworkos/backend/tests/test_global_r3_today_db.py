"""Today sub-screens end to end against a disposable PostgreSQL (global_r3_today_0001).

Runs only when ``PRACWORKOS_TEST_DATABASE_URL`` points at a throwaway database migrated to
``global_r3_today_0001`` or later.  Reuses the fixtures of ``test_global_extras_db`` (fresh organizations /
users / workspace per test) and adds a few Office tasks so the board buckets have rows.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import asyncpg
import pytest

from app.shared.testing import requires_database
from tests.test_global_extras_db import World, _dsn, admin_column, client, engine, ok, world  # noqa: F401 - fixtures

pytestmark = [requires_database, pytest.mark.asyncio]


async def _tasks(w: World) -> dict[str, object]:
    now = datetime.now(UTC)
    ids = {"due": uuid4(), "overdue": uuid4(), "done": uuid4(), "waiting": uuid4()}
    rows = (
        (ids["due"], "Prepare FSSAI renewal application", "IN_PROGRESS", "HIGH", now + timedelta(minutes=30), None),
        (ids["overdue"], "Submit GST return", "TODO", "NORMAL", now - timedelta(days=2), None),
        (ids["done"], "Upload bank KYC papers", "DONE", "NORMAL", now - timedelta(minutes=1), now - timedelta(minutes=5)),
        (ids["waiting"], "Office rent confirmation", "WAITING", "LOW", now + timedelta(days=2), None),
    )
    conn = await asyncpg.connect(_dsn())
    try:
        # Office reads resolve workspace grants (permitted_workspaces): give the owner's membership a
        # grants-all workspace role of its own (the throwaway database has no seeded workspace roles).
        role = uuid4()
        await conn.execute(
            "INSERT INTO roles (id, workspace_id, organization_id, key, name, description, scope, grants_all_workspace_permissions, version)"
            " VALUES ($1,$2,$3,$4,'Today test owner','test','WORKSPACE',true,1)",
            role, w.ws, w.org, f"today-test-{role.hex[:8]}",
        )
        await conn.execute(
            "INSERT INTO membership_roles (membership_id, role_id) SELECT id, $1 FROM memberships WHERE workspace_id=$2 AND user_id=$3",
            role, w.ws, w.owner,
        )
        for n, (tid, title, status, prio, due, completed) in enumerate(rows):
            await conn.execute(
                "INSERT INTO office_tasks (id, organization_id, workspace_id, reference_code, title, status, priority, due_at, completed_at,"
                " assigned_to_user_id, created_by_user_id, version) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$10,1)",
                tid, w.org, w.ws, f"TD-{tid.hex[:6]}-{n}", title, status, prio, due, completed, w.owner,
            )
    finally:
        await conn.close()
    return ids


async def test_board_buckets_and_own_data(world: World, engine) -> None:  # noqa: F811
    ids = await _tasks(world)
    api = client(engine, world.org, world.owner, "Sai Kumar")
    today = datetime.now(UTC).date().isoformat()

    focus = ok(await api.post("/api/v1/global/today/focus-blocks", json={
        "title": "Deep work: GST return review", "starts_at": datetime.now(UTC).isoformat(),
        "ends_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(), "workspace_id": str(world.ws), "linked_label": "GST Filing",
    }), 201)
    assert focus["minutes"] == 60 and focus["status"] == "PLANNED"
    focus = ok(await api.patch(f"/api/v1/global/today/focus-blocks/{focus['id']}", json={"status": "COMPLETED", "version": focus["version"]}))
    assert focus["completion_pct"] == 100
    stale = await api.patch(f"/api/v1/global/today/focus-blocks/{focus['id']}", json={"status": "PLANNED", "version": 1})
    assert stale.status_code == 409

    note = ok(await api.post("/api/v1/global/today/notes", json={"note_date": today, "title": "Check GST portal", "note_type": "CHECKLIST"}), 201)
    ok(await api.patch(f"/api/v1/global/today/notes/{note['id']}", json={"is_done": True}))
    bad = await api.post("/api/v1/global/today/notes", json={"note_date": today, "title": "x", "note_type": "POEM"})
    assert bad.status_code == 422

    fu = ok(await api.post("/api/v1/global/today/followups", json={
        "title": "Bank statement not received", "waiting_on": "BANK", "party_name": "HDFC Bank",
        "due_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(), "priority": "HIGH",
    }), 201)
    assert fu["waiting_on"] == "BANK"

    review = ok(await api.put(f"/api/v1/global/today/reviews/{today}", json={
        "accomplishments": ["Submitted FSSAI renewal"], "tomorrow_items": [{"text": "Call ABC Ltd", "done": False}], "submit": True,
    }))
    assert review["submitted_at"] and review["accomplishments"] == ["Submitted FSSAI renewal"]

    settings = ok(await api.put("/api/v1/global/today/settings", json={"settings": {"start_view": "my-day", "focus": {"daily_target_minutes": 180}}}))
    assert settings["settings"]["start_view"] == "my-day" and settings["settings"]["focus"]["daily_target_minutes"] == 180
    assert (await api.put("/api/v1/global/today/settings", json={"settings": {"start_view": "nowhere"}})).status_code == 422

    board = ok(await api.get("/api/v1/global/today/board", params={"day": today, "tz_offset": 0}))
    due_ids = {i["id"] for i in board["due_today"]}
    assert str(ids["due"]) in due_ids
    assert str(ids["overdue"]) in {i["id"] for i in board["overdue"]}
    assert str(ids["done"]) in {i["id"] for i in board["completed_today"]}
    assert str(ids["waiting"]) in {i["id"] for i in board["waiting_items"]}
    assert board["priorities"][0]["id"] in (str(ids["due"]), str(ids["overdue"]))
    overdue_row = next(i for i in board["priorities"] if i["id"] == str(ids["overdue"]))
    assert overdue_row["effective_priority"] == "HIGH" and "Overdue" in overdue_row["rule_reasons"]
    assert [f["id"] for f in board["focus_blocks"]] == [focus["id"]]
    assert board["notes"][0]["is_done"] is True
    assert board["followups"][0]["party_name"] == "HDFC Bank"
    assert board["review"]["tomorrow_items"] == [{"text": "Call ABC Ltd", "done": False}]
    assert board["settings"]["start_view"] == "my-day"
    assert any(s["key"].startswith("followup:") for s in board["suggestions"])
    assert board["completion_trend"][-1]["completed"] == len(board["completed_today"])

    events = await admin_column(
        "SELECT event_type FROM security_audit_events WHERE actor_user_id=$1 AND event_type LIKE 'global.today.%'", world.owner
    )
    assert {"global.today.focus_created", "global.today.note_created", "global.today.review_saved", "global.today.settings_saved"} <= set(events)

    ok(await api.delete(f"/api/v1/global/today/notes/{note['id']}"), 204)
    board = ok(await api.get("/api/v1/global/today/board", params={"day": today}))
    assert board["notes"] == []


async def test_today_data_is_private(world: World, engine) -> None:  # noqa: F811
    # the throwaway database has no organization_member role: make the second user an owner too, which
    # grants every permission and so proves the user_id filter (not RBAC) keeps Today data private
    conn = await asyncpg.connect(_dsn())
    try:
        await conn.execute(
            "INSERT INTO role_assignments (id, organization_id, principal_type, principal_id, role_id, scope_type, scope_id, version) "
            "SELECT $1, $2, 'USER', $3, id, 'ORGANIZATION', $2, 1 FROM roles WHERE key='organization_owner'",
            uuid4(), world.org, world.member,
        )
    finally:
        await conn.close()
    owner = client(engine, world.org, world.owner, "Sai Kumar")
    member = client(engine, world.org, world.member, "Anitha Reddy")
    outsider = client(engine, world.other_org, world.outsider, "Olly Outsider")
    today = datetime.now(UTC).date().isoformat()
    note = ok(await owner.post("/api/v1/global/today/notes", json={"note_date": today, "title": "Private note"}), 201)

    # same organization, another user: not visible, not editable
    board = ok(await member.get("/api/v1/global/today/board", params={"day": today}))
    assert board["notes"] == []
    assert (await member.patch(f"/api/v1/global/today/notes/{note['id']}", json={"is_done": True})).status_code == 404
    # other organization: RLS hides the row entirely
    assert (await outsider.delete(f"/api/v1/global/today/notes/{note['id']}")).status_code == 404
    rows = await admin_column("SELECT organization_id FROM global_today_notes WHERE id=$1", UUID(note["id"]))
    assert rows == [world.org]
    # a workspace from another organization is rejected
    bad = await outsider.post("/api/v1/global/today/notes", json={"note_date": today, "title": "x", "workspace_id": str(world.ws)})
    assert bad.status_code == 422
