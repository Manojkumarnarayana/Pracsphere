"""Ticket ↔ work-item bridge (DB04): agent handoff, validated
item_links, derived engineering status, permissions, audit and tenant
isolation."""

from datetime import UTC, datetime

import pytest
from tests.conftest import records_pg_insert


TENANT_KEY = "TEST"


@pytest.fixture(scope="module")
def agent_headers(client, make_user, login):
    email = make_user(
        "agent.bridge@example.com", ["service_agent"], persona="agent"
    )
    return login(email)


@pytest.fixture(scope="module")
def developer_headers(client, make_user, login):
    email = make_user(
        "dev.bridge@example.com", ["developer"], persona="developer"
    )
    return login(email)


@pytest.fixture(scope="module")
def employee_headers(client, make_user, login):
    email = make_user(
        "employee.bridge@example.com", ["employee"], persona="employee"
    )
    return login(email)


@pytest.fixture(scope="module")
def bridge_project(client, developer_headers):
    response = client.post(
        "/api/v1/delivery/projects",
        headers=developer_headers,
        json={"name": "Bridge Project", "key": "BRG"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_ticket(pgdb, *, number, request_type, priority=3, state="in_progress"):
    tenant = pgdb.tenants.find_one({"key": TENANT_KEY})
    now = datetime.now(UTC)

    records_pg_insert(
        {
            "tenant_id": str(tenant["_id"]),
            "number": number,
            "record_type": "incident",
            "request_type": request_type,
            "short_description": f"Bridge test {number}",
            "description": f"Requester description for {number}",
            "state": state,
            "priority": priority,
            "impact": 2,
            "urgency": 2,
            "active": True,
            "created_by": "system",
            "updated_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )
    return number


@pytest.fixture(scope="module")
def tickets(pgdb):
    return {
        "bug": make_ticket(
            pgdb, number="BUG7000001", request_type="bug", priority=1
        ),
        "incident": make_ticket(
            pgdb, number="INC7000001", request_type="incident", priority=2
        ),
        "change": make_ticket(
            pgdb, number="CHG7000001", request_type="change", priority=3
        ),
        "closed": make_ticket(
            pgdb,
            number="BUG7000002",
            request_type="bug",
            state="closed",
        ),
    }


def handoff(client, headers, number, **payload):
    return client.post(
        f"/api/v1/support/agent/requests/{number}/engineering",
        headers=headers,
        json={"project_key": "BRG", **payload},
    )


# ------------------------------------------------------------------
# Successful handoffs and type mapping
# ------------------------------------------------------------------


def test_bug_handoff_creates_bug_with_fixes_link(
    client, pgdb, agent_headers, bridge_project, tickets
):
    response = handoff(client, agent_headers, tickets["bug"])
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["work_item_key"].startswith("BRG-")
    assert body["item_type"] == "bug"
    assert body["link_type"] == "fixes"
    assert body["engineering"]["status"] == "queued"
    assert body["engineering"]["items"][0]["key"] == body["work_item_key"]

    item = pgdb.delivery_items.find_one({"key": body["work_item_key"]})
    assert item["status"] == "todo"
    assert item["priority"] == "highest"  # P1 ticket
    assert item["summary"] == f"Bridge test {tickets['bug']}"
    assert item["custom_fields"]["source"] == "support_handoff"
    assert (
        item["custom_fields"]["source_record_number"] == tickets["bug"]
    )
    # Requester description copied; no agent internals exist on it.
    assert tickets["bug"] in item["description"]

    link = pgdb.item_links.find_one(
        {"work_item_key": body["work_item_key"]}
    )
    assert link["itsm_record_type"] == "bug"
    assert link["itsm_record_number"] == tickets["bug"]
    assert link["link_type"] == "fixes"


def test_incident_handoff_creates_task(
    client, agent_headers, bridge_project, tickets
):
    response = handoff(client, agent_headers, tickets["incident"])
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["item_type"] == "task"
    assert body["link_type"] == "relates_to"


def test_change_handoff_creates_story_with_implements(
    client, agent_headers, bridge_project, tickets
):
    response = handoff(client, agent_headers, tickets["change"])
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["item_type"] == "story"
    assert body["link_type"] == "implements"


def test_second_handoff_is_intentional_but_allowed(
    client, agent_headers, bridge_project, tickets
):
    # Complex tickets may legitimately need several engineering items;
    # the UI warns, the API allows.
    response = handoff(client, agent_headers, tickets["bug"])
    assert response.status_code == 201, response.text


# ------------------------------------------------------------------
# Validation and guardrails
# ------------------------------------------------------------------


def test_handoff_rejects_unknown_ticket(
    client, agent_headers, bridge_project
):
    response = handoff(client, agent_headers, "BUG9999999")
    assert response.status_code == 404


def test_handoff_rejects_unknown_project(
    client, agent_headers, tickets
):
    response = client.post(
        f"/api/v1/support/agent/requests/{tickets['bug']}/engineering",
        headers=agent_headers,
        json={"project_key": "NOPE"},
    )
    assert response.status_code == 404
    assert "Project" in response.json()["detail"]


def test_handoff_rejects_invalid_link_type(
    client, agent_headers, bridge_project, tickets
):
    response = handoff(
        client, agent_headers, tickets["bug"], link_type="duplicates"
    )
    assert response.status_code == 422


def test_handoff_rejects_closed_ticket(
    client, agent_headers, bridge_project, tickets
):
    response = handoff(client, agent_headers, tickets["closed"])
    assert response.status_code == 400


def test_handoff_requires_bridge_permission(
    client, employee_headers, developer_headers, bridge_project, tickets
):
    for headers in (employee_headers, developer_headers):
        response = handoff(client, headers, tickets["bug"])
        assert response.status_code == 403


def test_engineering_projects_gated_and_listed(
    client, agent_headers, employee_headers, bridge_project
):
    response = client.get(
        "/api/v1/support/agent/engineering/projects",
        headers=agent_headers,
    )
    assert response.status_code == 200
    assert any(
        project["key"] == "BRG"
        for project in response.json()["items"]
    )

    denied = client.get(
        "/api/v1/support/agent/engineering/projects",
        headers=employee_headers,
    )
    assert denied.status_code == 403


# ------------------------------------------------------------------
# Delivery-side link validation (DB04.3 / DB04.4)
# ------------------------------------------------------------------


@pytest.fixture(scope="module")
def loose_item(client, developer_headers, bridge_project):
    response = client.post(
        "/api/v1/delivery/items",
        headers=developer_headers,
        json={
            "project_key": "BRG",
            "item_type": "task",
            "summary": "Link validation target",
        },
    )
    assert response.status_code == 201
    return response.json()


def link_payload(item, **overrides):
    return {
        "work_item_key": item["key"],
        "itsm_record_type": "bug",
        "itsm_record_number": "BUG7000001",
        "link_type": "relates_to",
        **overrides,
    }


def test_link_rejects_type_number_mismatch(
    client, developer_headers, loose_item, tickets
):
    response = client.post(
        "/api/v1/delivery/links",
        headers=developer_headers,
        json=link_payload(
            loose_item,
            itsm_record_type="bug",
            itsm_record_number=tickets["incident"],
        ),
    )
    assert response.status_code == 400
    assert "does not match" in response.json()["detail"]


def test_link_rejects_unsupported_type(
    client, developer_headers, loose_item
):
    response = client.post(
        "/api/v1/delivery/links",
        headers=developer_headers,
        json=link_payload(
            loose_item, itsm_record_type="service_request"
        ),
    )
    assert response.status_code == 400
    assert "Unsupported" in response.json()["detail"]


def test_link_rejects_missing_record(
    client, developer_headers, loose_item
):
    response = client.post(
        "/api/v1/delivery/links",
        headers=developer_headers,
        json=link_payload(
            loose_item, itsm_record_number="BUG8888888"
        ),
    )
    assert response.status_code == 404


def test_duplicate_identical_link_conflicts(
    client, developer_headers, loose_item, tickets
):
    first = client.post(
        "/api/v1/delivery/links",
        headers=developer_headers,
        json=link_payload(loose_item),
    )
    assert first.status_code == 201, first.text

    duplicate = client.post(
        "/api/v1/delivery/links",
        headers=developer_headers,
        json=link_payload(loose_item),
    )
    assert duplicate.status_code == 409


# ------------------------------------------------------------------
# Derived status, agent read, developer read
# ------------------------------------------------------------------


def test_derived_status_prefers_blocked(
    client, pgdb, agent_headers, developer_headers, bridge_project, tickets
):
    # Self-sufficient: create a fresh handoff item and drive it
    # through the workflow; any other linked items stay queued.
    created = handoff(client, agent_headers, tickets["bug"])
    assert created.status_code == 201, created.text
    key = created.json()["work_item_key"]

    summary = client.get(
        f"/api/v1/support/agent/requests/{tickets['bug']}/engineering",
        headers=agent_headers,
    ).json()
    assert summary["status"] == "queued"

    for status in ("in_progress", "blocked"):
        response = client.patch(
            f"/api/v1/delivery/items/{key}",
            headers=developer_headers,
            json={"status": status},
        )
        assert response.status_code == 200, response.text

    summary = client.get(
        f"/api/v1/support/agent/requests/{tickets['bug']}/engineering",
        headers=agent_headers,
    ).json()
    assert summary["status"] == "blocked"


def test_agent_detail_carries_engineering_context(
    client, agent_headers, tickets
):
    response = client.get(
        f"/api/v1/support/agent/requests/{tickets['bug']}",
        headers=agent_headers,
    )
    assert response.status_code == 200, response.text
    engineering = response.json()["context"]["engineering"]
    assert engineering["status"] in (
        "queued", "in_progress", "in_review", "blocked", "done"
    )
    assert len(engineering["items"]) >= 1


def test_developer_reads_safe_support_projection(
    client, developer_headers, loose_item, tickets
):
    response = client.get(
        f"/api/v1/delivery/items/{loose_item['key']}/support-records",
        headers=developer_headers,
    )
    assert response.status_code == 200, response.text
    rows = response.json()["items"]
    assert rows, "linked support record missing"

    record = rows[0]["record"]
    assert record["number"] == tickets["bug"]
    assert record["request_type"] == "bug"
    assert record["state"]
    assert record["priority"] == 1

    # Least privilege: no customer identifiers, assignment internals
    # or SLA machinery in the projection.
    for forbidden in (
        "customer_organization_id",
        "contact_id",
        "assignment_group",
        "assigned_to",
        "custom_fields",
        "sla_resolution_due_at",
    ):
        assert forbidden not in record, forbidden


def test_developer_cannot_use_agent_support_surface(
    client, developer_headers, tickets
):
    # The bridge must not turn developers into agents.
    reply = client.post(
        f"/api/v1/support/agent/requests/{tickets['bug']}/comments",
        headers=developer_headers,
        json={"body": "hi", "visibility": "public"},
    )
    assert reply.status_code == 403

    assign = client.patch(
        f"/api/v1/support/agent/requests/{tickets['bug']}/assignment",
        headers=developer_headers,
        json={"assigned_to": None, "assignment_group": "network"},
    )
    assert assign.status_code == 403


# ------------------------------------------------------------------
# Audit
# ------------------------------------------------------------------


def test_handoff_audited_internally(client, pgdb, tickets):
    entry = pgdb.audit_logs.find_one(
        {
            "entity_id": tickets["bug"],
            "action": "engineering.handoff.created",
        }
    )
    assert entry is not None
    assert entry["metadata"]["visibility"] == "internal"
    assert entry["metadata"]["work_item_key"].startswith("BRG-")
    assert entry["metadata"]["project_key"] == "BRG"
    assert entry["actor_id"]

    activity = pgdb.delivery_activity.find_one(
        {
            "work_item_key": entry["metadata"]["work_item_key"],
            "action": "itsm_link.created",
        }
    )
    assert activity is not None
    assert activity["metadata"]["itsm_record_number"] == tickets["bug"]


def test_employee_portal_timeline_hides_handoff(client, tickets):
    from app.modules.customers.employee_portal.router import (
        to_portal_activity,
    )

    hidden = to_portal_activity(
        {
            "id": "x",
            "action": "engineering.handoff.created",
            "actor_id": "agent",
            "changes": {},
            "metadata": {
                "visibility": "internal",
                "work_item_key": "BRG-1",
            },
            "created_at": datetime.now(UTC),
        },
        {},
    )
    assert hidden is None


# ------------------------------------------------------------------
# Tenant isolation
# ------------------------------------------------------------------


def test_cross_tenant_bridge_is_impossible(
    client, pgdb, make_user, login, tickets, bridge_project
):
    # A user whose default workspace is another tenant sees neither
    # the ticket nor the delivery project from tenant TEST.
    email = make_user(
        "outsider.bridge@example.com",
        ["service_agent", "developer"],
        persona="agent",
    )

    now = datetime.now(UTC)
    other = pgdb.tenants.insert_one(
        {
            "key": "OTHER",
            "slug": "other",
            "name": "Other Tenant",
            "active": True,
            "created_at": now,
        }
    )
    user = pgdb.users.find_one({"email": email})
    pgdb.tenant_memberships.update_one(
        {"user_id": str(user["_id"])},
        {
            "$set": {
                "tenant_id": str(other.inserted_id),
                "tenant_key": "OTHER",
            }
        },
    )

    headers = login(email)

    # Tenant A's ticket is invisible in tenant B...
    response = client.get(
        f"/api/v1/support/agent/requests/{tickets['bug']}",
        headers=headers,
    )
    assert response.status_code == 404

    # ...so no handoff can target it...
    response = handoff(client, headers, tickets["bug"])
    assert response.status_code == 404

    # ...and a delivery link cannot reference it either (the work
    # item lookup is scoped first, the record lookup after).
    response = client.post(
        "/api/v1/delivery/links",
        headers=headers,
        json={
            "work_item_key": "BRG-1",
            "itsm_record_type": "bug",
            "itsm_record_number": tickets["bug"],
            "link_type": "relates_to",
        },
    )
    assert response.status_code == 404
