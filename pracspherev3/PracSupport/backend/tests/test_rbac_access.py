"""RBAC enforcement tests: deny-by-default authentication, the central
permission policy for generated routers, seeded roles, group-role flow
and the effective-access inspector."""

import os

import pytest

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.identity import roles
from tests.conftest import identity_pg_unit


@pytest.fixture(autouse=True)
def _tables(pgdb):
    """The session `pgdb` fixture creates the PostgreSQL tables."""


# ------------------------------------------------------------------
# Authentication: deny by default
# ------------------------------------------------------------------


def test_api_requires_authentication(client):
    # Admin identity endpoints
    assert client.get("/api/v1/users").status_code == 401
    # Generated flat-slug router (previously anonymous)
    assert client.get("/api/v1/delivery-project-registry").status_code == 401
    # Generated nested delivery router (previously anonymous)
    assert client.get("/api/v1/delivery/agile/sprints").status_code == 401
    # Guarded router still returns 401 without a token
    assert client.get("/api/v1/support/agent/requests").status_code == 401
    # Generated operations governance router
    assert client.get("/api/v1/executive-war-room").status_code == 401


def test_public_surface_still_open(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/v1/health").status_code != 401
    assert client.get("/openapi.json").status_code == 200

    # Login stays reachable without a token (bad credentials 401 comes
    # from the handler, not the middleware gate).
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrong-password"},
    )
    assert response.status_code in (401, 429)


def test_public_prefix_matching_is_segment_aware(client):
    # "/api/v1/status" is public, but the generated module
    # "/api/v1/status-maintenance-windows" must NOT inherit that.
    assert client.get("/api/v1/status-maintenance-windows").status_code == 401


# ------------------------------------------------------------------
# Seeded roles: fresh database bootstrap
# ------------------------------------------------------------------


def test_service_agent_seeded_with_workspace_baseline(client, pgdb):
    role = pgdb.roles.find_one({"key": "service_agent"})
    assert role is not None, "service_agent must exist on a fresh database"

    permissions = set(role["permissions"])
    for code in (
        "support.read",
        "support.reply",
        "support.internal_note",
        "support.assignment.write",
        "support.bulk_update",
        "support.escalate",
        "incidents.read",
        "incidents.update",
        "customers.read",
        "search.read",
        "knowledge.read",
        "notifications.read",
        "problems.read",
        "major_incidents.read",
        "pir.read",
        "escalation.acknowledge",
        "escalation.resolve",
    ):
        assert code in permissions, f"service_agent missing {code}"

    assert "support.teams.write" not in permissions, (
        "management permissions must come from extra roles"
    )
    assert role["category"] == "Support"
    assert role["system"] is True


def test_all_persona_baseline_roles_seeded(client, pgdb):
    for key in (
        "platform_admin",
        "tenant_admin",
        "user_admin",
        "service_agent",
        "incident_manager",
        "problem_manager",
        "change_manager",
        "developer",
        "release_manager",
        "delivery_manager",
        "operations_engineer",
        "knowledge_manager",
        "employee",
        "client",
    ):
        assert pgdb.roles.find_one({"key": key}) is not None, key

    platform_admin = pgdb.roles.find_one({"key": "platform_admin"})
    assert "*" in platform_admin["permissions"]

    tenant_admin = pgdb.roles.find_one({"key": "tenant_admin"})
    assert "*" not in tenant_admin["permissions"]

    problem_manager = pgdb.roles.find_one({"key": "problem_manager"})
    assert "problems.manage" in problem_manager["permissions"]

    client_role = pgdb.roles.find_one({"key": "client"})
    assert "portal.client" in client_role["permissions"]


async def test_seeder_is_idempotent_and_preserves_custom_grants():
    from app.modules.identity.seed_roles import ensure_seeded_roles

    async with identity_pg_unit():
        pg = await current_pg()
        await ensure_seeded_roles()

        await q.update_one(
            pg, roles, roles.c.key == "service_agent",
            add_to_set={"permissions": "custom.extra_grant"},
        )

        await ensure_seeded_roles()
        await ensure_seeded_roles()

        count = await q.count(pg, roles, roles.c.key == "service_agent")
        assert count == 1

        role = await q.get(pg, roles, roles.c.key == "service_agent")
        assert "custom.extra_grant" in role["permissions"]
        assert "support.read" in role["permissions"]


# ------------------------------------------------------------------
# Authorization: 403 without the permission, success with it
# ------------------------------------------------------------------


def test_generated_router_denies_wrong_permission(client, make_user, login):
    email = make_user("employee.rbac@example.com", ["employee"], persona="employee")
    headers = login(email)

    response = client.get("/api/v1/delivery-project-registry", headers=headers)
    assert response.status_code == 403
    assert response.json()["required_permission"] == "delivery.read"

    # Writes require the write permission even for delivery readers.
    response = client.get("/api/v1/executive-war-room", headers=headers)
    assert response.status_code == 403


def test_generated_router_allows_correct_permission(client, make_user, login):
    email = make_user("developer.rbac@example.com", ["developer"], persona="developer")
    headers = login(email)

    response = client.get("/api/v1/delivery-project-registry", headers=headers)
    assert response.status_code == 200, response.text

    # Developer holds no operations.read: operations governance denied.
    response = client.get("/api/v1/executive-war-room", headers=headers)
    assert response.status_code == 403


def test_admin_endpoints_denied_without_admin_permission(
    client, make_user, login
):
    email = make_user("agent.rbac@example.com", ["service_agent"], persona="agent")
    headers = login(email)

    assert client.get("/api/v1/users", headers=headers).status_code == 403

    # Agent baseline works for the agent workspace.
    response = client.get("/api/v1/support/agent/requests", headers=headers)
    assert response.status_code == 200, response.text


def test_platform_admin_wildcard(client, make_user, login):
    email = make_user("admin.rbac@example.com", ["platform_admin"], persona="admin")
    headers = login(email)

    assert client.get("/api/v1/users", headers=headers).status_code == 200
    assert (
        client.get("/api/v1/delivery-project-registry", headers=headers).status_code
        == 200
    )


def test_employee_cannot_reach_agent_workspace(client, make_user, login):
    email = make_user("employee2.rbac@example.com", ["employee"], persona="employee")
    headers = login(email)

    response = client.get("/api/v1/support/agent/requests", headers=headers)
    assert response.status_code == 403


# ------------------------------------------------------------------
# Group roles flow into the effective permission set
# ------------------------------------------------------------------


def test_group_roles_flow_to_members(client, pgdb, make_user, login):
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    group = pgdb.groups.insert_one(
        {
            "name": "RBAC Test Squad",
            "name_normalized": "rbac test squad",
            "description": None,
            "member_ids": [],
            "role_keys": ["service_agent"],
            "created_at": now,
            "updated_at": now,
        }
    )

    email = make_user(
        "grouped.rbac@example.com",
        [],
        persona="agent",
        group_ids=[str(group.inserted_id)],
    )
    headers = login(email)

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    permissions = me.json()["permissions"]
    assert "support.read" in permissions

    # And the permission actually authorizes a request.
    response = client.get("/api/v1/support/agent/requests", headers=headers)
    assert response.status_code == 200, response.text


# ------------------------------------------------------------------
# Effective-access inspector
# ------------------------------------------------------------------


def test_effective_access_inspector(client, pgdb, make_user, login):
    inspected = make_user(
        "inspected.rbac@example.com",
        ["service_agent", "incident_manager"],
        persona="agent",
    )
    inspected_id = str(
        pgdb.users.find_one({"email": inspected})["_id"]
    )

    admin_email = make_user(
        "admin2.rbac@example.com", ["platform_admin"], persona="admin"
    )
    headers = login(admin_email)

    response = client.get(
        f"/api/v1/users/{inspected_id}/access", headers=headers
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["persona"] == "agent"
    assert body["workspace"]["path"] == "/support/agent-workspace"
    assert {"key": "service_agent", "name": "Service Agent"} in body["direct_roles"]
    assert "major_incidents.command" in body["effective_permissions"]
    assert "support.read" in body["effective_permissions"]

    modules = {m["key"]: m["allowed"] for m in body["modules"]}
    assert modules["support"] is True
    assert modules["admin"] is False

    # The inspector itself needs admin.users.read.
    agent_headers = login(inspected)
    denied = client.get(
        f"/api/v1/users/{inspected_id}/access", headers=agent_headers
    )
    assert denied.status_code == 403


# ------------------------------------------------------------------
# Developer role: engineering baseline, no legacy over-grants (DB01)
# ------------------------------------------------------------------


DEVELOPER_BASELINE = (
    "delivery.read",
    "delivery.write",
    "devops.read",
    "devops.write",
    "devops.review",
    "devops.pipeline",
    "work.read",
    "incidents.read",
    "major_incidents.read",
    "problems.read",
    "changes.read",
    "knowledge.read",
    "notifications.read",
    "search.read",
    "internal.dashboard",
    "implementation_brief.read",
    "implementation_brief.developer",
)

# Codes the legacy batch bootstraps attached to developer that the
# seeder must keep off the role (the review's over-grant findings).
DEVELOPER_FORBIDDEN = (
    "*",
    "secops.read",
    "grc.read",
    "compliance.read",
    "federation.read",
    "zero_trust.read",
    "automation.execute",
    "automation.read",
    "abac.read",
    "aiops.read",
    "oncall.read",
    "patch.read",
    "finops.read",
    "vulnerability.read",
    "data_governance.read",
    "platform_studio.read",
    "tenancy.read",
    "observability.read",
    "analytics.read",
    "ai.use",
    "ai.actions.plan",
    "support.read",
    "support.manage",
    "admin.access",
    "devops.admin",
    "devops.deploy",
    "changes.approve",
)


def test_developer_seeded_with_engineering_baseline(client, pgdb):
    role = pgdb.roles.find_one({"key": "developer"})
    assert role is not None, "developer must exist on a fresh database"

    permissions = set(role["permissions"])

    for code in DEVELOPER_BASELINE:
        assert code in permissions, f"developer missing {code}"

    for code in DEVELOPER_FORBIDDEN:
        assert code not in permissions, f"developer must not hold {code}"

    assert role["category"] == "Engineering"
    assert role["system"] is True


async def test_developer_legacy_overgrants_converge():
    """A database that lived through the legacy batch bootstraps must
    converge to the same developer role as a fresh database."""

    from app.modules.identity.seed_roles import (
        LEGACY_OVERGRANTS,
        ensure_seeded_roles,
    )

    legacy_grants = [
        "secops.read",
        "grc.read",
        "compliance.read",
        "automation.execute",
        "federation.read",
        "zero_trust.read",
        "oncall.read",
        "patch.read",
        "finops.read",
        "aiops.read",
        "abac.read",
        "tenancy.read",
        "delivery.manage_members",
        "ai.memory.write",
    ]

    # Every simulated legacy grant must actually be on the prune list.
    assert set(legacy_grants) <= set(LEGACY_OVERGRANTS["developer"])

    # The prune list and the seeded baseline must stay disjoint, or
    # the seeder would grant and revoke the same code forever.
    assert not set(LEGACY_OVERGRANTS["developer"]) & set(DEVELOPER_BASELINE)

    async with identity_pg_unit():
        pg = await current_pg()
        await ensure_seeded_roles()

        await q.update_one(
            pg, roles, roles.c.key == "developer",
            add_to_set={"permissions": {"$each": legacy_grants}},
        )

        await ensure_seeded_roles()

        role = await q.get(pg, roles, roles.c.key == "developer")
        permissions = set(role["permissions"])

        for code in legacy_grants:
            assert code not in permissions, f"legacy {code} survived"

        for code in DEVELOPER_BASELINE:
            assert code in permissions, f"baseline {code} lost"

        # Admin-added custom grants outside the prune list survive.
        await q.update_one(
            pg, roles, roles.c.key == "developer",
            add_to_set={"permissions": "custom.developer_grant"},
        )
        await ensure_seeded_roles()
        role = await q.get(pg, roles, roles.c.key == "developer")
        assert "custom.developer_grant" in role["permissions"]

        await q.update_one(
            pg, roles, roles.c.key == "developer",
            pull={"permissions": "custom.developer_grant"},
        )


def test_developer_baseline_authorizes_engineering_reads(
    client, make_user, login
):
    email = make_user(
        "developer2.rbac@example.com", ["developer"], persona="developer"
    )
    headers = login(email)

    # problems.read now clears the problem-management guard. The
    # probe is data-independent (404 = authorized, past the guard):
    # other suites seed partial problem docs that break the /problems
    # list response model, and TestClient re-raises that server-side.
    response = client.get("/api/v1/problems/PRB-DOES-NOT-EXIST", headers=headers)
    assert response.status_code == 404, response.text

    # The pruned platform reads stay shut (tenancy needs tenancy.read).
    response = client.get("/api/v1/tenancy/tenants", headers=headers)
    assert response.status_code == 403
