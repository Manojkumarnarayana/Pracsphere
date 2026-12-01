"""Agent request workspace tests (Requests module redesign batch):
relationships, watchers, contextual suggestions, resolution codes and
the due_soon queue.

Endpoint tests run against the real test database via the session
TestClient from conftest.py.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.modules.customers.agent_workspace.service import (
    queue_condition,
    suggestion_terms,
    to_agent_activity,
)
from app.modules.customers.employee_portal.router import to_portal_activity
from app.db.tables.problem_mi import problems
from tests.conftest import records_pg_get, records_pg_insert, requests_pg_insert


NOW = datetime.now(UTC)


# ------------------------------------------------------------------
# Unit: due_soon queue and suggestion term extraction
# ------------------------------------------------------------------

def test_due_soon_queue_condition():
    from sqlalchemy import and_
    from sqlalchemy.dialects import postgresql

    condition = queue_condition(
        "due_soon", user_id="agent-1", team_groups=[], now=NOW
    )

    sql = str(
        and_(*condition).compile(dialect=postgresql.dialect())
    )
    params = and_(*condition).compile(dialect=postgresql.dialect()).params

    assert "records.state IN (__[POSTCOMPILE_state_1])" in sql
    assert params["state_1"] == ["new", "in_progress", "on_hold"]

    # resolution branch: due within the horizon
    assert "records.sla_resolution_due_at > %(sla_resolution_due_at_1)s" in sql
    assert "records.sla_resolution_due_at <= %(sla_resolution_due_at_2)s" in sql
    assert params["sla_resolution_due_at_1"] == NOW
    assert params["sla_resolution_due_at_2"] == NOW + timedelta(hours=4)

    # First-response urgency only counts while unanswered.
    assert "records.first_response_at IS NULL" in sql


def test_suggestion_terms_drop_noise():
    terms = suggestion_terms(
        "Unable to open the ADT installer, error when deploying"
    )

    assert "installer" in terms
    assert "deploying" in terms

    # Stopwords and short tokens never become match terms.
    assert "unable" not in terms
    assert "error" not in terms
    assert "when" not in terms
    assert "to" not in terms


# ------------------------------------------------------------------
# Unit: attachment activity mapping
# ------------------------------------------------------------------

def audit_entry(action, *, metadata=None, changes=None):
    return {
        "id": "entry-1",
        "entity_type": "incident",
        "entity_id": "INC0000001",
        "action": action,
        "actor_id": "agent-1",
        "metadata": metadata or {},
        "changes": changes or {},
        "created_at": NOW,
    }


def test_attachment_event_maps_to_attachment_kind():
    item = to_agent_activity(
        audit_entry(
            "incident.commented",
            metadata={
                "body": "Attached file: log.txt",
                "visibility": "public",
                "attachment": True,
                "attachment_id": "abc123",
                "filename": "log.txt",
            },
        ),
        {},
    )

    assert item.kind == "attachment"
    assert item.visibility == "public"
    assert item.attachment_id == "abc123"


def test_internal_attachment_keeps_internal_visibility():
    entry = audit_entry(
        "incident.internal_note",
        metadata={
            "body": "Attached file: secret.txt",
            "visibility": "internal",
            "attachment": True,
            "attachment_id": "def456",
        },
    )

    item = to_agent_activity(entry, {})

    assert item.kind == "attachment"
    assert item.visibility == "internal"

    # And the portal mapper must still drop it entirely.
    assert to_portal_activity(entry, {}) is None


# ------------------------------------------------------------------
# Endpoint fixtures
# ------------------------------------------------------------------

@pytest.fixture(scope="module")
def agent(make_user, login):
    email = make_user(
        "requests.agent@test.local",
        ["service_agent"],
        persona="agent",
    )
    return login(email)


@pytest.fixture(scope="module")
def agent_user_id(pgdb, agent):
    doc = pgdb.users.find_one({"email": "requests.agent@test.local"})
    return str(doc["_id"])


@pytest.fixture(scope="module")
def viewer(pgdb, make_user, login):
    """A user with support.read but no assignment/update rights."""

    now = datetime.now(UTC)

    pgdb.roles.update_one(
        {"key": "requests_viewer_test"},
        {
            "$set": {
                "key": "requests_viewer_test",
                "name": "Requests Viewer (test)",
                "permissions": ["support.read"],
                "system": False,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )

    email = make_user(
        "requests.viewer@test.local",
        ["requests_viewer_test"],
        persona="agent",
    )
    return login(email)


@pytest.fixture(scope="module")
def viewer_user_id(pgdb, viewer):
    doc = pgdb.users.find_one({"email": "requests.viewer@test.local"})
    return str(doc["_id"])


@pytest.fixture(scope="module")
def tenant_id(pgdb):
    return str(pgdb.tenants.find_one({"key": "TEST"})["_id"])


def record(number, tenant_id, **overrides):
    doc = {
        "tenant_id": tenant_id,
        "record_type": "incident",
        "request_type": "incident",
        "active": True,
        "number": number,
        "short_description": f"Request workspace test {number}",
        "state": "in_progress",
        "impact": 3,
        "urgency": 3,
        "priority": 3,
        "created_at": NOW - timedelta(hours=3),
        "updated_at": NOW - timedelta(minutes=10),
    }
    doc.update(overrides)
    return doc


@pytest.fixture(scope="module")
def seeded(pgdb, tenant_id):
    records_pg_insert(
        *[
            record(
                "RINC0001",
                tenant_id,
                short_description="Payroll export fails with timeout",
            ),
            record(
                "RINC0002",
                tenant_id,
                short_description="Payroll export timeout on submit",
            ),
            record(
                "RINC0003",
                tenant_id,
                short_description="Completely unrelated printer jam",
            ),
            record(
                "RINC0004",
                tenant_id,
                short_description="Payroll export slow for finance",
            ),
            record(
                "RINC0006",
                tenant_id,
                short_description="Payroll export failure in reports",
            ),
        ]
    )

    requests_pg_insert(
        problems,
        {
            "number": "RPRB0001",
            "title": "Payroll export timeout under load",
            "state": "known_error",
            "known_error": True,
            "workaround": "Retry the payroll export after 22:00.",
            "public_workaround": None,
            "created_at": NOW - timedelta(days=2),
            "updated_at": NOW - timedelta(days=1),
        },
        tenant_id,
    )

    return True


# ------------------------------------------------------------------
# Relationships
# ------------------------------------------------------------------

def test_link_related_is_bidirectional(client, agent, seeded, pgdb):
    response = client.post(
        "/api/v1/support/agent/requests/RINC0001/relationships",
        json={"kind": "related", "target": "RINC0003"},
        headers=agent,
    )

    assert response.status_code == 201, response.text

    source = records_pg_get("RINC0001")
    target = records_pg_get("RINC0003")

    assert "RINC0003" in source["related_numbers"]
    assert "RINC0001" in target["related_numbers"]


def test_set_parent_and_mark_duplicate(client, agent, seeded, pgdb):
    parent = client.post(
        "/api/v1/support/agent/requests/RINC0002/relationships",
        json={"kind": "parent", "target": "RINC0001"},
        headers=agent,
    )

    assert parent.status_code == 201, parent.text
    assert parent.json()["parent_number"] == "RINC0001"

    duplicate = client.post(
        "/api/v1/support/agent/requests/RINC0004/relationships",
        json={"kind": "duplicate", "target": "RINC0001"},
        headers=agent,
    )

    assert duplicate.status_code == 201, duplicate.text
    assert duplicate.json()["duplicate_of"] == "RINC0001"


def test_detail_context_carries_relationships(client, agent, seeded):
    response = client.get(
        "/api/v1/support/agent/requests/RINC0001",
        headers=agent,
    )

    assert response.status_code == 200, response.text

    context = response.json()["context"]

    by_relationship = {
        (item["relationship"], item["number"])
        for item in context["related_records"]
    }

    assert ("related", "RINC0003") in by_relationship
    assert ("child", "RINC0002") in by_relationship
    assert ("duplicate", "RINC0004") in by_relationship
    assert context["child_count"] == 1


def test_self_link_rejected(client, agent, seeded):
    response = client.post(
        "/api/v1/support/agent/requests/RINC0001/relationships",
        json={"kind": "related", "target": "RINC0001"},
        headers=agent,
    )

    assert response.status_code == 400
    assert "itself" in response.json()["detail"]


def test_unknown_target_rejected(client, agent, seeded):
    response = client.post(
        "/api/v1/support/agent/requests/RINC0001/relationships",
        json={"kind": "parent", "target": "RINC9999"},
        headers=agent,
    )

    assert response.status_code == 400


def test_unlink_related_removes_both_sides(client, agent, seeded, pgdb):
    response = client.delete(
        "/api/v1/support/agent/requests/RINC0001"
        "/relationships/related/RINC0003",
        headers=agent,
    )

    assert response.status_code == 200, response.text

    source = records_pg_get("RINC0001")
    target = records_pg_get("RINC0003")

    assert "RINC0003" not in (source.get("related_numbers") or [])
    assert "RINC0001" not in (target.get("related_numbers") or [])


def test_relationship_requires_incidents_update(client, viewer, seeded):
    response = client.post(
        "/api/v1/support/agent/requests/RINC0001/relationships",
        json={"kind": "related", "target": "RINC0003"},
        headers=viewer,
    )

    assert response.status_code == 403


# ------------------------------------------------------------------
# Watchers
# ------------------------------------------------------------------

def test_add_and_list_watchers(
    client, agent, seeded, viewer_user_id
):
    response = client.post(
        "/api/v1/support/agent/requests/RINC0001/watchers",
        json={"email": "requests.viewer@test.local"},
        headers=agent,
    )

    assert response.status_code == 201, response.text

    items = response.json()["items"]

    assert any(item["user_id"] == viewer_user_id for item in items)

    listed = client.get(
        "/api/v1/support/agent/requests/RINC0001/watchers",
        headers=agent,
    )

    assert listed.status_code == 200
    assert any(
        item["user_id"] == viewer_user_id
        for item in listed.json()["items"]
    )


def test_watcher_add_requires_assignment_write(client, viewer, seeded):
    response = client.post(
        "/api/v1/support/agent/requests/RINC0001/watchers",
        json={"email": "requests.agent@test.local"},
        headers=viewer,
    )

    assert response.status_code == 403


def test_watcher_cannot_remove_others_without_permission(
    client, viewer, seeded, agent_user_id
):
    response = client.delete(
        f"/api/v1/support/agent/requests/RINC0001"
        f"/watchers/{agent_user_id}",
        headers=viewer,
    )

    assert response.status_code == 403


def test_watcher_can_remove_self(
    client, viewer, seeded, viewer_user_id
):
    response = client.delete(
        f"/api/v1/support/agent/requests/RINC0001"
        f"/watchers/{viewer_user_id}",
        headers=viewer,
    )

    assert response.status_code == 200
    assert all(
        item["user_id"] != viewer_user_id
        for item in response.json()["items"]
    )


# ------------------------------------------------------------------
# Contextual suggestions
# ------------------------------------------------------------------

def test_duplicate_suggestions_score_similar_subjects(
    client, agent, seeded
):
    response = client.get(
        "/api/v1/support/agent/requests/RINC0001/duplicates",
        headers=agent,
    )

    assert response.status_code == 200, response.text

    items = response.json()["items"]
    numbers = [item["number"] for item in items]

    # Similar payroll subjects rank; already-linked records (the
    # child RINC0002, the duplicate RINC0004) and unrelated ones
    # never surface.
    assert "RINC0006" in numbers
    assert "RINC0002" not in numbers
    assert "RINC0004" not in numbers
    assert "RINC0003" not in numbers

    for item in items:
        assert 0 < item["score"] <= 1


def test_known_error_suggestions_match_kedb(client, agent, seeded):
    response = client.get(
        "/api/v1/support/agent/requests/RINC0001/known-errors",
        headers=agent,
    )

    assert response.status_code == 200, response.text

    items = response.json()["items"]

    assert any(item["number"] == "RPRB0001" for item in items)

    match = next(
        item for item in items if item["number"] == "RPRB0001"
    )

    assert match["workaround"].startswith("Retry")
    assert match["published"] is False
    assert 0 < match["score"] <= 1


# ------------------------------------------------------------------
# Resolution codes
# ------------------------------------------------------------------

def test_resolve_with_code_and_root_cause(client, agent, seeded, pgdb):
    response = client.patch(
        "/api/v1/support/agent/requests/RINC0003/status",
        json={
            "state": "resolved",
            "resolution_notes": "Cleared the paper feed.",
            "resolution_code": "fixed",
            "root_cause": "Jammed feed roller.",
        },
        headers=agent,
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["resolution_code"] == "fixed"
    assert body["root_cause"] == "Jammed feed roller."
    assert body["resolved_by_name"] == "Requests.Agent"

    stored = records_pg_get("RINC0003")

    assert stored["resolution_code"] == "fixed"
    assert stored["resolved_by_name"] == "Requests.Agent"


def test_resolve_still_requires_notes(client, agent, seeded):
    response = client.patch(
        "/api/v1/support/agent/requests/RINC0001/status",
        json={"state": "resolved", "resolution_code": "fixed"},
        headers=agent,
    )

    assert response.status_code == 400


def test_requested_for_filter(client, agent, seeded, pgdb, tenant_id):
    records_pg_insert(
        record(
            "RINC0005",
            tenant_id,
            short_description="Requester filter probe",
            requested_for_user_id="probe-user-1",
        )
    )

    response = client.get(
        "/api/v1/support/agent/requests",
        params={"requested_for": "probe-user-1"},
        headers=agent,
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total"] == 1
    assert body["items"][0]["number"] == "RINC0005"
