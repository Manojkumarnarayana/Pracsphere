"""Brief → work-item integration (DB07): planning creates the
engineering work item + implements link, idempotently, atomically and
only for ready decisions."""

from datetime import UTC, datetime

import pytest
from tests.conftest import notifications_pg_find


BRIEF_CONTENT = (
    "Implement the governed change with the shared React component "
    "library, keeping the existing SEO content intact."
)


@pytest.fixture(scope="module")
def actors(client, make_user, login, pgdb):
    result = {}
    for key, roles, persona in (
        ("requester", ["employee"], "employee"),
        ("agent", ["service_agent"], "agent"),
        ("bpm", ["business_process_manager"], "agent"),
        ("developer", ["developer"], "developer"),
        ("scrum", ["scrum_master"], "developer"),
    ):
        email = make_user(
            f"brief.wi.{key}@example.com", roles, persona=persona
        )
        user = pgdb.users.find_one({"email": email})
        result[key] = {
            "email": email,
            "id": str(user["_id"]),
            "headers": login(email),
        }
    return result


@pytest.fixture(scope="module")
def project(client, actors):
    response = client.post(
        "/api/v1/delivery/projects",
        headers=actors["developer"]["headers"],
        json={"name": "Brief Work Project", "key": "BWP"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_brief_at_planning(client, actors, title):
    """CHG + brief walked to the scrum-master stage."""

    response = client.post(
        "/api/v1/support/employee/tickets",
        json={
            "short_description": title,
            "description": "Current:\nOld.\n\nRequested:\nNew.",
            "category": "Change Request",
            "request_type": "change",
            "impact": 2,
            "urgency": 2,
            "priority": 2,
        },
        headers=actors["requester"]["headers"],
    )
    assert response.status_code == 201, response.text
    number = response.json()["number"]

    response = client.post(
        f"/api/v1/implementation-briefs/{number}",
        json={
            "content": BRIEF_CONTENT,
            "summary": "Initial brief",
            "references": [],
        },
        headers=actors["requester"]["headers"],
    )
    assert response.status_code == 201, response.text

    for stage in ("agent", "bpm", "developer"):
        response = client.post(
            f"/api/v1/implementation-briefs/{number}/stage-decision",
            json={"decision": "approve"},
            headers=actors[stage]["headers"],
        )
        assert response.status_code == 200, (stage, response.text)

    return number


def plan(client, actors, number, **payload):
    return client.post(
        f"/api/v1/implementation-briefs/{number}/plan-decision",
        json=payload,
        headers=actors["scrum"]["headers"],
    )


# ------------------------------------------------------------------
# Ready decisions create linked engineering work
# ------------------------------------------------------------------


def test_ready_for_backlog_creates_linked_backlog_item(
    client, pgdb, actors, project
):
    number = make_brief_at_planning(client, actors, "Backlog planning")

    response = plan(
        client, actors, number,
        decision="ready_for_backlog", project_key="BWP",
    )
    assert response.status_code == 200, response.text
    body = response.json()

    key = body["work_item_key"]
    assert key and key.startswith("BWP-")

    item = pgdb.delivery_items.find_one({"key": key})
    assert item["status"] == "backlog"
    assert item["item_type"] == "story"
    assert item["summary"] == "Backlog planning"
    assert BRIEF_CONTENT in item["description"]
    assert item["priority"] == "high"  # P2 CHG
    assert item["custom_fields"]["source"] == "implementation_brief"
    assert item["custom_fields"]["source_record_number"] == number
    assert item["custom_fields"]["source_brief_version"] == 1

    link = pgdb.item_links.find_one({"work_item_key": key})
    assert link["itsm_record_type"] == "change"
    assert link["itsm_record_number"] == number
    assert link["link_type"] == "implements"

    brief = pgdb.implementation_briefs.find_one({"number": number})
    assert brief["work_item_key"] == key

    # Audits on both sides, engineering internals kept internal.
    assert (
        pgdb.audit_logs.find_one(
            {
                "entity_type": "implementation_brief",
                "entity_id": number,
                "action": "implementation_brief.work_item_created",
            }
        )
        is not None
    )
    ticket_side = pgdb.audit_logs.find_one(
        {
            "entity_type": "incident",
            "entity_id": number,
            "action": "implementation_brief.work_item_created",
        }
    )
    assert ticket_side is not None
    assert ticket_side["metadata"]["visibility"] == "internal"

    # Requester hears at business level only: no work-item key.
    notification = next(iter(notifications_pg_find(
        {
            "event_type": "implementation_brief.planned",
            "resolved_user_id": actors["requester"]["id"],
            "source_id": number,
        }
    )), None)
    assert notification is not None
    assert key not in notification["title"]
    assert key not in notification["message"]


def test_planning_is_idempotent_on_retry(client, pgdb, actors, project):
    number = make_brief_at_planning(client, actors, "Retry planning")

    first = plan(
        client, actors, number,
        decision="ready_for_backlog", project_key="BWP",
    )
    assert first.status_code == 200
    key = first.json()["work_item_key"]

    # Double click / client retry / refresh-resubmit.
    second = plan(
        client, actors, number,
        decision="ready_for_backlog", project_key="BWP",
    )
    assert second.status_code == 200
    assert second.json()["work_item_key"] == key

    assert (
        pgdb.item_links.count_documents(
            {"itsm_record_number": number}
        )
        == 1
    )
    assert (
        pgdb.delivery_items.count_documents(
            {"custom_fields": {"source_record_number": number}}
        )
        == 1
    )


def test_ready_for_sprint_semantics(client, pgdb, actors, project):
    tenant = pgdb.tenants.find_one({"key": "TEST"})
    now = datetime.now(UTC)
    pgdb.sprints.insert_one(
        {
            "tenant_id": str(tenant["_id"]),
            "key": "BWP-S1",
            "project_key": "BWP",
            "name": "Sprint 1",
            "state": "active",
            "sequence": 1,
            "created_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )
    pgdb.sprints.insert_one(
        {
            "tenant_id": str(tenant["_id"]),
            "key": "BWP-S0",
            "project_key": "BWP",
            "name": "Sprint 0",
            "state": "closed",
            "sequence": 0,
            "created_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )

    # Without a sprint: todo, no sprint attached.
    number = make_brief_at_planning(client, actors, "Sprint w/o sprint")
    response = plan(
        client, actors, number,
        decision="ready_for_sprint", project_key="BWP",
    )
    assert response.status_code == 200
    item = pgdb.delivery_items.find_one(
        {"key": response.json()["work_item_key"]}
    )
    assert item["status"] == "todo"
    assert item.get("sprint_key") is None

    # With an explicit active sprint: attached + activity written.
    number = make_brief_at_planning(client, actors, "Sprint w/ sprint")
    response = plan(
        client, actors, number,
        decision="ready_for_sprint",
        project_key="BWP",
        sprint_key="BWP-S1",
    )
    assert response.status_code == 200
    key = response.json()["work_item_key"]
    item = pgdb.delivery_items.find_one({"key": key})
    assert item["sprint_key"] == "BWP-S1"
    assert (
        pgdb.delivery_activity.find_one(
            {"work_item_key": key, "action": "sprint.assigned"}
        )
        is not None
    )

    # Closed sprint: clean rejection, planning still open, no item.
    number = make_brief_at_planning(client, actors, "Closed sprint")
    response = plan(
        client, actors, number,
        decision="ready_for_sprint",
        project_key="BWP",
        sprint_key="BWP-S0",
    )
    assert response.status_code == 400
    brief = pgdb.implementation_briefs.find_one({"number": number})
    assert brief["active_stage"] == "scrum_master"
    assert brief.get("work_item_key") is None


# ------------------------------------------------------------------
# Guardrails
# ------------------------------------------------------------------


def test_rejection_and_deferral_create_nothing(
    client, pgdb, actors, project
):
    for decision in ("rejected", "deferred"):
        number = make_brief_at_planning(
            client, actors, f"No item on {decision}"
        )
        response = plan(client, actors, number, decision=decision)
        assert response.status_code == 200, response.text

        brief = pgdb.implementation_briefs.find_one({"number": number})
        assert brief.get("work_item_key") is None
        assert (
            pgdb.item_links.find_one({"itsm_record_number": number})
            is None
        )


def test_missing_or_unknown_project_rejected_cleanly(
    client, pgdb, actors, project
):
    number = make_brief_at_planning(client, actors, "Bad project")

    response = plan(client, actors, number, decision="ready_for_backlog")
    assert response.status_code == 400
    assert "project" in response.json()["detail"].lower()

    response = plan(
        client, actors, number,
        decision="ready_for_backlog", project_key="NOPE",
    )
    assert response.status_code == 404

    # No partial records; planning still open.
    brief = pgdb.implementation_briefs.find_one({"number": number})
    assert brief["active_stage"] == "scrum_master"
    assert (
        pgdb.item_links.find_one({"itsm_record_number": number})
        is None
    )


def test_wrong_stage_cannot_plan(client, pgdb, actors, project):
    # Fresh brief still at the agent stage.
    response = client.post(
        "/api/v1/support/employee/tickets",
        json={
            "short_description": "Too early to plan",
            "description": "Current:\nOld.\n\nRequested:\nNew.",
            "category": "Change Request",
            "request_type": "change",
            "impact": 3,
            "urgency": 3,
            "priority": 3,
        },
        headers=actors["requester"]["headers"],
    )
    assert response.status_code == 201, response.text
    number = response.json()["number"]

    created = client.post(
        f"/api/v1/implementation-briefs/{number}",
        json={
            "content": BRIEF_CONTENT,
            "summary": "Initial brief",
            "references": [],
        },
        headers=actors["requester"]["headers"],
    )
    assert created.status_code == 201, created.text

    response = plan(
        client, actors, number,
        decision="ready_for_backlog", project_key="BWP",
    )
    assert response.status_code == 409
    assert (
        pgdb.item_links.find_one({"itsm_record_number": number})
        is None
    )


def test_link_failure_compensates_fully(
    client, pgdb, actors, project, monkeypatch
):
    """work item succeeds → link fails: no orphan item, planning
    reopens for a clean retry."""

    import app.modules.delivery.service as delivery_service

    number = make_brief_at_planning(client, actors, "Compensation")

    async def exploding_link(*args, **kwargs):
        raise RuntimeError("link storage unavailable")

    monkeypatch.setattr(
        delivery_service, "add_record_link", exploding_link
    )

    # TestClient re-raises server-side exceptions.
    with pytest.raises(RuntimeError, match="link storage unavailable"):
        plan(
            client, actors, number,
            decision="ready_for_backlog", project_key="BWP",
        )

    monkeypatch.undo()

    brief = pgdb.implementation_briefs.find_one({"number": number})
    assert brief["active_stage"] == "scrum_master"
    assert brief["status"] == "in_review"
    assert brief.get("work_item_key") is None
    assert (
        pgdb.delivery_items.find_one(
            {"custom_fields": {"source_record_number": number}}
        )
        is None
    )

    # And the retry now completes normally.
    response = plan(
        client, actors, number,
        decision="ready_for_backlog", project_key="BWP",
    )
    assert response.status_code == 200, response.text
    assert response.json()["work_item_key"]


def test_tenant_isolation_for_planning(
    client, pgdb, make_user, login, actors, project
):
    number = make_brief_at_planning(client, actors, "Tenant guard")

    email = make_user(
        "outsider.brief.wi@example.com",
        ["scrum_master"],
        persona="developer",
    )
    now = datetime.now(UTC)
    other = pgdb.tenants.find_one({"key": "OTHER"})
    other_id = (
        str(other["_id"])
        if other
        else str(
            pgdb.tenants.insert_one(
                {
                    "key": "OTHER",
                    "slug": "other",
                    "name": "Other Tenant",
                    "active": True,
                    "created_at": now,
                }
            ).inserted_id
        )
    )
    user = pgdb.users.find_one({"email": email})
    pgdb.tenant_memberships.update_one(
        {"user_id": str(user["_id"])},
        {"$set": {"tenant_id": other_id, "tenant_key": "OTHER"}},
    )
    headers = login(email)

    # Tenant B's scrum master cannot even see tenant A's brief, so no
    # cross-tenant planning (and no cross-tenant work item) exists.
    response = client.post(
        f"/api/v1/implementation-briefs/{number}/plan-decision",
        json={"decision": "ready_for_backlog", "project_key": "BWP"},
        headers=headers,
    )
    assert response.status_code == 404
