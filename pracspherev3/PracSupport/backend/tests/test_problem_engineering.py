"""Problems ↔ engineering (DB08): developer read access without
governance powers, work-item↔problem links through the bridge,
fix-status derivation from engineering work, owner notifications and
list robustness."""

from datetime import UTC, datetime

import pytest
from app.db import query as q
from app.db.tables.problem_mi import problems
from tests.conftest import notifications_pg_find, requests_pg_insert, requests_pg_run


@pytest.fixture(scope="module")
def problem_manager(client, make_user, login, pgdb):
    email = make_user(
        "pm.eng@example.com", ["problem_manager"], persona="agent"
    )
    user = pgdb.users.find_one({"email": email})
    return {"email": email, "id": str(user["_id"]), "headers": login(email)}


@pytest.fixture(scope="module")
def developer(client, make_user, login, pgdb):
    email = make_user(
        "dev.eng.prb@example.com", ["developer"], persona="developer"
    )
    user = pgdb.users.find_one({"email": email})
    return {"email": email, "id": str(user["_id"]), "headers": login(email)}


@pytest.fixture(scope="module")
def employee(client, make_user, login, pgdb):
    email = make_user(
        "employee.eng.prb@example.com", ["employee"], persona="employee"
    )
    user = pgdb.users.find_one({"email": email})
    return {"email": email, "id": str(user["_id"]), "headers": login(email)}


@pytest.fixture(scope="module")
def project(client, developer):
    response = client.post(
        "/api/v1/delivery/projects",
        headers=developer["headers"],
        json={"name": "Problem Engineering", "key": "PENG"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_problem(client, problem_manager, title):
    response = client.post(
        "/api/v1/problems",
        headers=problem_manager["headers"],
        json={"short_description": title, "priority": 2},
    )
    assert response.status_code == 201, response.text
    return response.json()["number"]


def make_item(client, developer, **overrides):
    payload = {
        "project_key": "PENG",
        "item_type": "task",
        "summary": "Problem fix work",
        "status": "todo",
        **overrides,
    }
    response = client.post(
        "/api/v1/delivery/items",
        headers=developer["headers"],
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def link_from_delivery(client, developer, key, number, link_type="fixes"):
    return client.post(
        "/api/v1/delivery/links",
        headers=developer["headers"],
        json={
            "work_item_key": key,
            "itsm_record_type": "problem",
            "itsm_record_number": number,
            "link_type": link_type,
        },
    )


def fix_status(client, headers, number):
    response = client.get(
        f"/api/v1/problems/{number}", headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


# ------------------------------------------------------------------
# Developer access (DB08.3-4, DB08.29)
# ------------------------------------------------------------------


def test_developer_reads_problems_without_governance_powers(
    client, developer, problem_manager, project
):
    number = make_problem(
        client, problem_manager, "Auth refresh loop recurs"
    )

    # Read surfaces open.
    assert (
        client.get("/api/v1/problems", headers=developer["headers"])
        .status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/problems/search", headers=developer["headers"]
        ).status_code
        == 200
    )
    detail = client.get(
        f"/api/v1/problems/{number}", headers=developer["headers"]
    )
    assert detail.status_code == 200
    assert (
        client.get(
            "/api/v1/known-errors", headers=developer["headers"]
        ).status_code
        == 200
    )

    # Governance stays closed: status, assignment, KE marking,
    # publication, resolution.
    checks = [
        client.post(
            f"/api/v1/problems/{number}/status",
            headers=developer["headers"],
            json={"state": "under_investigation"},
        ),
        client.post(
            f"/api/v1/problems/{number}/assign",
            headers=developer["headers"],
            json={"owner_user_id": developer["id"]},
        ),
        client.post(
            f"/api/v1/problems/{number}/known-error",
            headers=developer["headers"],
            json={"workaround": "Reload the workspace."},
        ),
        client.post(
            f"/api/v1/problems/{number}/publish",
            headers=developer["headers"],
            json={
                "public_title": "t",
                "public_summary": "s",
                "public_workaround": "w",
            },
        ),
        client.post(
            f"/api/v1/problems/{number}/resolve",
            headers=developer["headers"],
            json={"resolution_summary": "done"},
        ),
    ]
    for response in checks:
        assert response.status_code == 403, response.text


def test_problem_listing_tolerates_partial_documents(
    client, pgdb, developer, problem_manager, project
):
    # The exact malformed shape other suites (and legacy data) leave
    # behind — this used to 500 the whole listing.
    tenant = pgdb.tenants.find_one({"key": "TEST"})
    requests_pg_insert(
        problems,
        {
            "number": "RPRB9990001",
            "title": "Partial legacy problem",
            "state": "known_error",
            "known_error": True,
            "workaround": "Retry later.",
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        },
        str(tenant["_id"]),
    )

    response = client.get(
        "/api/v1/problems", headers=developer["headers"]
    )
    assert response.status_code == 200, response.text

    response = client.get(
        "/api/v1/known-errors", headers=developer["headers"]
    )
    assert response.status_code == 200, response.text


# ------------------------------------------------------------------
# Bridge links (DB08.5-7, DB08.30)
# ------------------------------------------------------------------


def test_developer_links_work_item_to_problem(
    client, pgdb, developer, problem_manager, project
):
    number = make_problem(client, problem_manager, "Linkable problem")
    item = make_item(client, developer)

    created = link_from_delivery(
        client, developer, item["key"], number
    )
    assert created.status_code == 201, created.text

    duplicate = link_from_delivery(
        client, developer, item["key"], number
    )
    assert duplicate.status_code == 409

    missing = link_from_delivery(
        client, developer, item["key"], "PRB9999999"
    )
    assert missing.status_code == 404

    mismatch = client.post(
        "/api/v1/delivery/links",
        headers=developer["headers"],
        json={
            "work_item_key": item["key"],
            "itsm_record_type": "problem",
            "itsm_record_number": "INC0000001",
            "link_type": "fixes",
        },
    )
    assert mismatch.status_code == 400


def test_problem_manager_links_existing_item_without_delivery_grants(
    client, pgdb, developer, problem_manager, employee, project
):
    number = make_problem(client, problem_manager, "PM-linked problem")
    item = make_item(client, developer)

    response = client.post(
        f"/api/v1/problems/{number}/engineering",
        headers=problem_manager["headers"],
        json={"work_item_key": item["key"], "link_type": "fixes"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["items"][0]["key"] == item["key"]

    # Audited on the problem.
    assert (
        pgdb.audit_logs.find_one(
            {
                "entity_type": "problem",
                "entity_id": number,
                "action": "problem.engineering_linked",
            }
        )
        is not None
    )

    # Unknown work item → clean 404.
    response = client.post(
        f"/api/v1/problems/{number}/engineering",
        headers=problem_manager["headers"],
        json={"work_item_key": "PENG-99999", "link_type": "fixes"},
    )
    assert response.status_code == 404

    # Developers and employees cannot use the governance-side link
    # endpoint (developers link from the delivery side instead).
    for headers in (developer["headers"], employee["headers"]):
        response = client.post(
            f"/api/v1/problems/{number}/engineering",
            headers=headers,
            json={"work_item_key": item["key"]},
        )
        assert response.status_code == 403


# ------------------------------------------------------------------
# Fix-status derivation (DB08.14-16, DB08.31)
# ------------------------------------------------------------------


def test_fix_status_follows_engineering_work(
    client, pgdb, developer, problem_manager, project
):
    number = make_problem(client, problem_manager, "Fix status flow")

    # No fix work at all.
    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "none"
    assert detail["engineering"]["status"] == "none"

    # Planned (todo) work → change_requested.
    item = make_item(client, developer)
    assert link_from_delivery(
        client, developer, item["key"], number
    ).status_code == 201

    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "change_requested"
    assert detail["problem"]["engineering"]["total"] == 1

    # In progress.
    client.patch(
        f"/api/v1/delivery/items/{item['key']}",
        headers=developer["headers"],
        json={"status": "in_progress"},
    )
    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "in_progress"

    # Blocked maps into in_progress (vocabulary has no blocked).
    client.patch(
        f"/api/v1/delivery/items/{item['key']}",
        headers=developer["headers"],
        json={"status": "blocked"},
    )
    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "in_progress"
    assert detail["problem"]["engineering"]["blocked"] == 1

    # Done → implemented (single fix).
    for status in ("in_progress", "in_review", "done"):
        client.patch(
            f"/api/v1/delivery/items/{item['key']}",
            headers=developer["headers"],
            json={"status": status},
        )
    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "implemented"

    # A second active item reopens the aggregate: NOT implemented.
    second = make_item(client, developer, status="in_progress")
    assert link_from_delivery(
        client, developer, second["key"], number, "relates_to"
    ).status_code == 201

    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "in_progress"
    assert detail["problem"]["engineering"]["total"] == 2

    # Cancelled items stop counting.
    client.patch(
        f"/api/v1/delivery/items/{second['key']}",
        headers=developer["headers"],
        json={"status": "cancelled"},
    )
    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "implemented"


def test_legacy_fix_status_rules_preserved(
    client, pgdb, developer, problem_manager, project
):
    number = make_problem(client, problem_manager, "Legacy fix rule")

    tenant = pgdb.tenants.find_one({"key": "TEST"})
    requests_pg_run(
        lambda pg: q.update_one(
            pg, problems, problems.c.number == number, set_={"permanent_fix": "Upgrade the client library."}
        ),
        str(tenant["_id"]),
    )

    detail = fix_status(client, developer["headers"], number)
    assert detail["problem"]["fix_status"] == "fix_identified"


# ------------------------------------------------------------------
# Owner notification + problem-side activity (DB08.25-26)
# ------------------------------------------------------------------


def test_completion_notifies_problem_owner_once(
    client, pgdb, developer, problem_manager, project
):
    number = make_problem(client, problem_manager, "Owner notify")

    assign = client.post(
        f"/api/v1/problems/{number}/assign",
        headers=problem_manager["headers"],
        json={"owner_user_id": problem_manager["id"]},
    )
    assert assign.status_code == 200, assign.text

    item = make_item(client, developer, status="in_progress")
    assert link_from_delivery(
        client, developer, item["key"], number
    ).status_code == 201

    for status in ("in_review", "done"):
        client.patch(
            f"/api/v1/delivery/items/{item['key']}",
            headers=developer["headers"],
            json={"status": status},
        )

    notifications = list(
        notifications_pg_find(
            {
                "event_type": "engineering.work_completed",
                "resolved_user_id": problem_manager["id"],
                "source_id": number,
            }
        )
    )
    assert len(notifications) == 1
    assert notifications[0]["source_type"] == "problem"

    # Repeated done saves stay silent (terminal no-op + dedupe key).
    client.patch(
        f"/api/v1/delivery/items/{item['key']}",
        headers=developer["headers"],
        json={"status": "done"},
    )
    assert (
        len(notifications_pg_find(
            {
                "event_type": "engineering.work_completed",
                "resolved_user_id": problem_manager["id"],
                "source_id": number,
            }
        ))
        == 1
    )

    # Internal problem-side activity exists; fix status itself is
    # derived at read time, so no synthetic status-change activity.
    audit = pgdb.audit_logs.find_one(
        {
            "entity_type": "problem",
            "entity_id": number,
            "action": "engineering.work_completed",
        }
    )
    assert audit is not None
    assert audit["metadata"]["visibility"] == "internal"


# ------------------------------------------------------------------
# Tenant isolation (DB08.30)
# ------------------------------------------------------------------


def test_cross_tenant_problem_link_impossible(
    client, pgdb, make_user, login, developer, problem_manager, project
):
    number = make_problem(client, problem_manager, "Tenant guard")

    email = make_user(
        "outsider.prb.eng@example.com",
        ["developer", "problem_manager"],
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

    # Tenant A's problem is invisible from tenant B…
    assert (
        client.get(
            f"/api/v1/problems/{number}", headers=headers
        ).status_code
        == 404
    )

    # …and neither bridge side can create a cross-tenant relation.
    response = client.post(
        "/api/v1/delivery/links",
        headers=headers,
        json={
            "work_item_key": "PENG-1",
            "itsm_record_type": "problem",
            "itsm_record_number": number,
            "link_type": "fixes",
        },
    )
    assert response.status_code == 404

    response = client.post(
        f"/api/v1/problems/{number}/engineering",
        headers=headers,
        json={"work_item_key": "PENG-1"},
    )
    assert response.status_code == 404
