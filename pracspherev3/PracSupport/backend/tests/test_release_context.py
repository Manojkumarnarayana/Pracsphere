"""Release & deployment context (DB09): DCR numbering separation,
legacy CHG compatibility, the authorization-state regression,
role-bundled release/change authority, traceability chain and safe
deployment outcome on the bridge."""

from datetime import UTC, datetime

import pytest
from tests.conftest import records_pg_get, records_pg_insert


TENANT_KEY = "TEST"


@pytest.fixture(scope="module")
def release_manager(client, make_user, login, pgdb):
    email = make_user(
        "rm.rel@example.com", ["release_manager"], persona="developer"
    )
    user = pgdb.users.find_one({"email": email})
    return {"email": email, "id": str(user["_id"]), "headers": login(email)}


@pytest.fixture(scope="module")
def change_manager(client, make_user, login, pgdb):
    email = make_user(
        "cm.rel@example.com", ["change_manager"], persona="agent"
    )
    user = pgdb.users.find_one({"email": email})
    return {"email": email, "id": str(user["_id"]), "headers": login(email)}


@pytest.fixture(scope="module")
def developer(client, make_user, login, pgdb):
    email = make_user(
        "dev.rel@example.com", ["developer"], persona="developer"
    )
    user = pgdb.users.find_one({"email": email})
    return {"email": email, "id": str(user["_id"]), "headers": login(email)}


@pytest.fixture(scope="module")
def employee(client, make_user, login, pgdb):
    email = make_user(
        "employee.rel@example.com", ["employee"], persona="employee"
    )
    user = pgdb.users.find_one({"email": email})
    return {"email": email, "id": str(user["_id"]), "headers": login(email)}


def tenant_id(pgdb):
    return str(pgdb.tenants.find_one({"key": TENANT_KEY})["_id"])


# ------------------------------------------------------------------
# Numbering (DB09.2/4, DB09.38/39)
# ------------------------------------------------------------------


def test_devops_change_records_mint_dcr_numbers(
    client, pgdb, release_manager, employee
):
    # Support-side change ticket keeps the CHG family…
    response = client.post(
        "/api/v1/support/employee/tickets",
        json={
            "short_description": "Support change ticket",
            "description": "Current:\nOld.\n\nRequested:\nNew.",
            "category": "Change Request",
            "request_type": "change",
            "impact": 3,
            "urgency": 3,
            "priority": 3,
        },
        headers=employee["headers"],
    )
    assert response.status_code == 201, response.text
    support_number = response.json()["number"]
    assert support_number.startswith("CHG")

    # …while a NEW DevOps change record mints DCR from its own
    # dedicated counter.
    response = client.post(
        "/api/v1/changes",
        headers=release_manager["headers"],
        json={
            "short_description": "Deploy payroll service v2",
            "change_type": "normal",
        },
    )
    assert response.status_code == 201, response.text
    devops_number = response.json()["number"]
    assert devops_number.startswith("DCR"), devops_number
    assert len(devops_number) == len("DCR0000001")

    # No cross-family collision is possible.
    assert (
        records_pg_get(devops_number) is None
    )
    assert (
        pgdb.change_records.find_one({"number": support_number})
        is None
    )


def test_legacy_chg_devops_records_still_work(
    client, pgdb, developer
):
    now = datetime.now(UTC)
    pgdb.change_records.insert_one(
        {
            "tenant_id": tenant_id(pgdb),
            "number": "CHG7770001",
            "sequence": 7770001,
            "source": "devops_auto",
            "short_description": "Legacy devops change",
            "state": "authorized",
            "risk": "moderate",
            "change_type": "normal",
            "deployment_number": "DEP7770001",
            "environment_key": "production",
            "repository_key": "pracsphere-api",
            "delivery_keys": ["RELT-77"],
            "created_by": "legacy",
            "created_at": now,
            "updated_at": now,
        }
    )

    listing = client.get(
        "/api/v1/devops/change-records",
        headers=developer["headers"],
    )
    assert listing.status_code == 200, listing.text
    numbers = [item["number"] for item in listing.json()["items"]]
    assert "CHG7770001" in numbers

    # Still traceable through its delivery key.
    trace = client.get(
        "/api/v1/devops/traceability/RELT-77",
        headers=developer["headers"],
    )
    assert trace.status_code == 200
    assert [
        change["number"] for change in trace.json()["changes"]
    ] == ["CHG7770001"]


def test_authorization_state_no_longer_breaks_listing(
    client, pgdb, developer
):
    # MANDATORY regression (DB09.5/40): auto-created records reach
    # "authorization" when their deployment needs approval; the old
    # response Literal 500'd on it.
    now = datetime.now(UTC)
    pgdb.change_records.insert_one(
        {
            "tenant_id": tenant_id(pgdb),
            "number": "DCR7770002",
            "sequence": 7770002,
            "source": "devops_auto",
            "short_description": "Awaiting authorization",
            "state": "authorization",
            "risk": "moderate",
            "change_type": "normal",
            "deployment_number": "DEP7770002",
            "environment_key": "production",
            "repository_key": "pracsphere-api",
            "delivery_keys": [],
            "created_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )

    response = client.get(
        "/api/v1/devops/change-records",
        headers=developer["headers"],
    )
    assert response.status_code == 200, response.text
    states = {
        item["number"]: item["state"]
        for item in response.json()["items"]
    }
    assert states.get("DCR7770002") == "authorization"


# ------------------------------------------------------------------
# Role authority without wildcard (DB09.7, DB09.31-33, DB09.41)
# ------------------------------------------------------------------


@pytest.fixture(scope="module")
def pending_deployment(pgdb):
    now = datetime.now(UTC)
    pgdb.deployments.insert_one(
        {
            "tenant_id": tenant_id(pgdb),
            "number": "DEP7770010",
            "sequence": 7770010,
            "environment_key": "production",
            "repository_key": "pracsphere-api",
            "release_version": "v2.0.0",
            "status": "pending_approval",
            "delivery_keys": [],
            "change_number": None,
            "created_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )
    return "DEP7770010"


def test_release_manager_approves_deployment_without_wildcard(
    client, pgdb, release_manager, developer, pending_deployment
):
    # Developer holds devops.read/review/pipeline — not deploy.
    denied = client.post(
        f"/api/v1/devops/runtime/deployments/{pending_deployment}/approvals",
        headers=developer["headers"],
        json={"decision": "approved"},
    )
    assert denied.status_code == 403

    approved = client.post(
        f"/api/v1/devops/runtime/deployments/{pending_deployment}/approvals",
        headers=release_manager["headers"],
        json={"decision": "approved", "note": "Change window open"},
    )
    assert approved.status_code == 201, approved.text

    audit = pgdb.audit_logs.find_one(
        {
            "entity_type": "deployment",
            "entity_id": pending_deployment,
            "action": "devops.deployment.approval_decided",
        }
    )
    assert audit is not None
    assert audit["actor_id"] == release_manager["id"]


def test_rollback_stays_with_deploy_authority(
    client, pgdb, release_manager, developer
):
    now = datetime.now(UTC)
    pgdb.deployments.insert_one(
        {
            "tenant_id": tenant_id(pgdb),
            "number": "DEP7770011",
            "sequence": 7770011,
            "environment_key": "staging",
            "repository_key": "pracsphere-api",
            "release_version": "v2.0.1",
            "status": "succeeded",
            "delivery_keys": [],
            "created_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )

    denied = client.post(
        "/api/v1/devops/operations/deployments/DEP7770011/rollback",
        headers=developer["headers"],
        json={"reason": "regression"},
    )
    assert denied.status_code == 403

    accepted = client.post(
        "/api/v1/devops/operations/deployments/DEP7770011/rollback",
        headers=release_manager["headers"],
        json={"reason": "regression in checkout"},
    )
    assert accepted.status_code == 200, accepted.text

    audit = pgdb.audit_logs.find_one(
        {
            "entity_id": "DEP7770011",
            "action": "devops.deployment.rollback_requested",
        }
    )
    assert audit is not None


def test_change_manager_approves_devops_change_without_wildcard(
    client, change_manager, developer, release_manager
):
    created = client.post(
        "/api/v1/changes",
        headers=release_manager["headers"],
        json={
            "short_description": "Approve-me change",
            "change_type": "normal",
            "implementation_plan": "Deploy build 42",
            "test_plan": "Run smoke suite",
            "rollback_plan": "Redeploy build 41",
        },
    )
    assert created.status_code == 201, created.text
    number = created.json()["number"]

    # Walk the lifecycle to the state that accepts approvals:
    # draft -> assessment -> authorization.
    for state in ("assessment", "authorization"):
        moved = client.post(
            f"/api/v1/changes/{number}/transition",
            headers=release_manager["headers"],
            json={"state": state},
        )
        assert moved.status_code == 200, moved.text

    denied = client.post(
        f"/api/v1/changes/{number}/approvals",
        headers=developer["headers"],
        json={"decision": "approved"},
    )
    assert denied.status_code == 403

    approved = client.post(
        f"/api/v1/changes/{number}/approvals",
        headers=change_manager["headers"],
        json={"decision": "approved", "note": "CAB reviewed"},
    )
    assert approved.status_code == 201, approved.text


# ------------------------------------------------------------------
# Traceability chain (DB09.11, DB09.42)
# ------------------------------------------------------------------


def seed_chain(pgdb, key, suffix):
    now = datetime.now(UTC)
    tid = tenant_id(pgdb)

    pgdb.commits.insert_one(
        {
            "tenant_id": tid,
            "repository_key": "pracsphere-api",
            "sha": f"a4f21e{suffix}",
            "branch_name": f"fix/{key.lower()}",
            "message": f"{key} fix token refresh",
            "author_name": "Dev",
            "author_email": "dev@x",
            "parent_shas": [],
            "delivery_keys": [key],
            "committed_at": now,
            "created_at": now,
        }
    )
    pgdb.pull_requests.insert_one(
        {
            "tenant_id": tid,
            "number": f"PR-90{suffix}",
            "sequence": int(f"90{suffix}"),
            "repository_key": "pracsphere-api",
            "title": f"Fix {key}",
            "source_branch": f"fix/{key.lower()}",
            "target_branch": "main",
            "state": "merged",
            "commit_shas": [f"a4f21e{suffix}"],
            "delivery_keys": [key],
            "author_user_id": "dev",
            "created_at": now,
            "updated_at": now,
            "merged_at": now,
        }
    )
    pgdb.pipeline_runs.insert_one(
        {
            "tenant_id": tid,
            "number": f"RUN-44{suffix}",
            "sequence": int(f"44{suffix}"),
            "pipeline_key": "api-ci",
            "repository_key": "pracsphere-api",
            "branch_name": "main",
            "trigger": "merge",
            "status": "succeeded",
            "delivery_keys": [key],
            "created_by": "dev",
            "started_at": now,
            "completed_at": now,
            "created_at": now,
            "updated_at": now,
        }
    )
    pgdb.deployments.insert_one(
        {
            "tenant_id": tid,
            "number": f"DEP-12{suffix}",
            "sequence": int(f"12{suffix}"),
            "environment_key": "production",
            "repository_key": "pracsphere-api",
            "release_version": "v2.8.4",
            "status": "succeeded",
            "delivery_keys": [key],
            "change_number": f"DCR888000{suffix}",
            "created_by": "rm",
            "started_at": now,
            "completed_at": now,
            "created_at": now,
            "updated_at": now,
        }
    )
    pgdb.change_records.insert_one(
        {
            "tenant_id": tid,
            "number": f"DCR888000{suffix}",
            "sequence": int(f"888000{suffix}"),
            "source": "devops_auto",
            "short_description": f"Deploy fix for {key}",
            "state": "implemented",
            "risk": "moderate",
            "change_type": "normal",
            "deployment_number": f"DEP-12{suffix}",
            "environment_key": "production",
            "repository_key": "pracsphere-api",
            "delivery_keys": [key],
            "created_by": "rm",
            "created_at": now,
            "updated_at": now,
        }
    )


def test_traceability_returns_the_connected_chain_only(
    client, pgdb, developer, employee
):
    seed_chain(pgdb, "RELT-1", "1")
    seed_chain(pgdb, "RELT-2", "2")  # unrelated chain

    response = client.get(
        "/api/v1/devops/traceability/RELT-1",
        headers=developer["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert [c["sha"] for c in body["commits"]] == ["a4f21e1"]
    assert [p["number"] for p in body["pull_requests"]] == ["PR-901"]
    assert [r["number"] for r in body["pipeline_runs"]] == ["RUN-441"]
    assert [d["number"] for d in body["deployments"]] == ["DEP-121"]
    assert [c["number"] for c in body["changes"]] == ["DCR8880001"]

    # Employees never see engineering traceability.
    denied = client.get(
        "/api/v1/devops/traceability/RELT-1",
        headers=employee["headers"],
    )
    assert denied.status_code == 403


# ------------------------------------------------------------------
# Bridge deployment outcome (DB09.27)
# ------------------------------------------------------------------


def test_agent_engineering_summary_carries_safe_deployment_outcome(
    client, pgdb, developer, make_user, login
):
    email = make_user(
        "agent.rel@example.com", ["service_agent"], persona="agent"
    )
    agent_headers = login(email)

    now = datetime.now(UTC)
    records_pg_insert(
        {
            "tenant_id": tenant_id(pgdb),
            "number": "BUG7710001",
            "record_type": "incident",
            "request_type": "bug",
            "short_description": "Deployed bug",
            "state": "in_progress",
            "priority": 2,
            "active": True,
            "created_by": "system",
            "updated_by": "system",
            "created_at": now,
            "updated_at": now,
        }
    )

    # Distinct project key: RELT-* delivery keys are already used as
    # opaque traceability references by the chain tests above.
    project = client.post(
        "/api/v1/delivery/projects",
        headers=developer["headers"],
        json={"name": "Release Bridge", "key": "RELB"},
    )
    assert project.status_code in (201, 409)

    item = client.post(
        "/api/v1/delivery/items",
        headers=developer["headers"],
        json={
            "project_key": "RELB",
            "item_type": "bug",
            "summary": "Deployed fix",
        },
    )
    assert item.status_code == 201, item.text
    key = item.json()["key"]

    link = client.post(
        "/api/v1/delivery/links",
        headers=developer["headers"],
        json={
            "work_item_key": key,
            "itsm_record_type": "bug",
            "itsm_record_number": "BUG7710001",
            "link_type": "fixes",
        },
    )
    assert link.status_code == 201, link.text

    pgdb.deployments.insert_one(
        {
            "tenant_id": tenant_id(pgdb),
            "number": "DEP7710001",
            "sequence": 7710001,
            "environment_key": "production",
            "repository_key": "pracsphere-api",
            "release_version": "v3.1.0",
            "status": "succeeded",
            "delivery_keys": [key],
            "created_by": "rm",
            "created_at": now,
            "completed_at": now,
            "updated_at": now,
        }
    )

    summary = client.get(
        "/api/v1/support/agent/requests/BUG7710001/engineering",
        headers=agent_headers,
    )
    assert summary.status_code == 200, summary.text
    deployment = summary.json()["items"][0]["latest_deployment"]
    assert deployment["environment_key"] == "production"
    assert deployment["status"] == "succeeded"
    assert deployment["release_version"] == "v3.1.0"
    # Outcome only — no commands, secrets or repository internals.
    assert set(deployment.keys()) <= {
        "number",
        "environment_key",
        "status",
        "release_version",
        "completed_at",
    }

    # Ticket state untouched by deployment success (DB09.29).
    record = records_pg_get("BUG7710001")
    assert record["state"] == "in_progress"
