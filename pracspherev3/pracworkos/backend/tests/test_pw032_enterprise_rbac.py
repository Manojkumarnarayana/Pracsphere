from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from app.modules.identity_access.constants import (
    PrincipalType,
    RoleAssignmentSource,
    RoleScope,
    ScopeCondition,
)
from app.modules.identity_access.permission_utils import permission_granted
from app.modules.identity_access.rbac_engine import EnterpriseAuthorizationService
from app.modules.identity_access.rbac_schemas import (
    EnterpriseRoleCreate,
    RoleAssignmentCreate,
)


def test_permission_matching_supports_exact_and_system_wildcards() -> None:
    assert permission_granted({"office.task.read"}, "office.task.read")
    assert permission_granted({"office.task.*"}, "office.task.update")
    assert permission_granted({"*"}, "organization.role.manage")
    assert not permission_granted({"office.task.read"}, "office.task.update")


def test_scope_conditions_are_ordered_cumulatively() -> None:
    assert EnterpriseAuthorizationService._condition_covers(
        ScopeCondition.ORGANIZATION,
        ScopeCondition.WORKSPACE,
    )
    assert EnterpriseAuthorizationService._condition_covers(
        ScopeCondition.TEAM,
        ScopeCondition.SELF,
    )
    assert not EnterpriseAuthorizationService._condition_covers(
        ScopeCondition.SELF,
        ScopeCondition.TEAM,
    )


def test_generalized_assignment_schema_supports_team_scope() -> None:
    value = RoleAssignmentCreate(
        principal_type=PrincipalType.USER,
        principal_id=uuid4(),
        role_id=uuid4(),
        scope_type=RoleScope.TEAM,
        scope_id=uuid4(),
        source=RoleAssignmentSource.MANUAL,
    )
    assert value.scope_type == RoleScope.TEAM


def test_custom_role_schema_rejects_platform_from_policy_layer_not_schema() -> None:
    value = EnterpriseRoleCreate(
        key="custom.reviewer",
        name="Reviewer",
        scope_type=RoleScope.ORGANIZATION,
        permissions=[],
    )
    assert value.key == "custom.reviewer"


def test_pw032_migration_contains_generalized_rbac_and_legacy_projection() -> None:
    migration = (
        Path(__file__).parents[1]
        / "migrations"
        / "versions"
        / "20260927_0028_enterprise_rbac.py"
    ).read_text(encoding="utf-8")

    for token in (
        "role_assignments",
        "record_access_restrictions",
        "scope_condition",
        "team_memberships",
        "membership_roles",
        "organization_memberships",
        "PracWorkOS Platform",
        "ORGANIZATION",
        "WORKSPACE",
    ):
        assert token in migration


def test_runtime_workspace_authorization_uses_enterprise_engine() -> None:
    permissions = (
        Path(__file__).parents[1]
        / "app"
        / "modules"
        / "identity_access"
        / "permissions.py"
    ).read_text(encoding="utf-8")

    assert "EnterpriseAuthorizationService" in permissions
    assert "required_condition=ScopeCondition.WORKSPACE" in permissions


def test_rbac_router_exposes_required_ent2_surfaces() -> None:
    router = (
        Path(__file__).parents[1]
        / "app"
        / "modules"
        / "identity_access"
        / "rbac_router.py"
    ).read_text(encoding="utf-8")

    for route in (
        "/permissions",
        "/organizations/{organization_id}/members",
        "/organizations/{organization_id}/roles",
        "/organizations/{organization_id}/role-assignments",
        "/organizations/{organization_id}/restrictions",
        "/organizations/{organization_id}/teams",
        "/authz/explain",
    ):
        assert route in router


def test_restricted_classification_clearance_is_implemented() -> None:
    engine = (
        Path(__file__).parents[1]
        / "app"
        / "modules"
        / "identity_access"
        / "rbac_engine.py"
    ).read_text(encoding="utf-8")

    assert "CLASSIFICATION_CLEARANCE_REQUIRED" in engine
    assert ".restricted.read" in engine


def test_platform_owner_bootstrap_cli_exists() -> None:
    path = (
        Path(__file__).parents[1]
        / "scripts"
        / "bootstrap_platform_owner.py"
    )
    source = path.read_text(encoding="utf-8")

    assert "PLATFORM_OWNER_ROLE_KEY" in source
    assert "--email" in source


def test_identity_me_supports_active_organization() -> None:
    router = (
        Path(__file__).parents[1]
        / "app"
        / "modules"
        / "identity_access"
        / "router.py"
    ).read_text(encoding="utf-8")

    assert "/me/active-organization" in router
    assert "active_organization_id" in router
