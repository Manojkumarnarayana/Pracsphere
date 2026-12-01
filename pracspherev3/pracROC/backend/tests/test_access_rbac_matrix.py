import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.rbac import (
    get_matrix,
    grant_role_permission,
    revoke_role_permission,
    update_role,
)
from app.models.rbac_history import RbacHistory
from app.models.rbac_role_permission import RbacRolePermission
from app.schemas.rbac import RbacRolePermissionCreate, RbacRoleUpdate
from tests.access_slice_fakes import FakeSession, make_context, params, sql


def make_role(name, *, system=False, active=True):
    return SimpleNamespace(
        id=uuid.uuid4(),
        role_code=name.upper().replace(" ", "_"),
        role_name=name,
        description=None,
        system_defined=system,
        active=active,
        notes=None,
    )


def make_permission(code, module="CLIENTS"):
    return SimpleNamespace(
        id=uuid.uuid4(),
        permission_code=code,
        permission_name=code.replace(".", " ").title(),
        module_code=module,
        description=None,
        system_defined=True,
        active=True,
    )


def make_grant(role, permission, *, scope_type="TENANT", scope_reference="*"):
    return SimpleNamespace(
        id=uuid.uuid4(),
        role_id=role.id,
        permission_id=permission.id,
        scope_type=scope_type,
        scope_reference=scope_reference,
    )


# --- matrix ---------------------------------------------------------------


def test_matrix_requires_rbac_admin():
    db = FakeSession([])

    with pytest.raises(HTTPException) as denied:
        get_matrix(db=db, context=make_context(role="member"))

    assert denied.value.status_code == 403
    assert db.statements == []


def test_matrix_returns_roles_with_counts_in_four_queries():
    partner, clerk = make_role("Partner", system=True), make_role("Article Clerk")
    read, create = make_permission("clients.read"), make_permission("clients.create")
    retired_permission_id = uuid.uuid4()
    grants = [
        make_grant(partner, read),
        make_grant(partner, create),
        make_grant(clerk, read),
        # A grant on a retired permission is not part of the matrix.
        SimpleNamespace(
            id=uuid.uuid4(),
            role_id=clerk.id,
            permission_id=retired_permission_id,
            scope_type="TENANT",
            scope_reference="*",
        ),
    ]
    db = FakeSession([[partner, clerk], [read, create], grants, [(partner.id, 4)]])

    output = get_matrix(db=db, context=make_context())

    assert len(db.statements) == 4
    by_name = {role.role_name: role for role in output.roles}
    assert by_name["Partner"].member_count == 4
    assert by_name["Partner"].permission_count == 2
    assert by_name["Article Clerk"].member_count == 0
    assert by_name["Article Clerk"].permission_count == 1
    assert len(output.grants) == 3
    assert output.can_edit_system_roles is False


def test_matrix_queries_are_scoped_to_the_callers_tenant():
    context = make_context()
    db = FakeSession([[], [], [], []])

    get_matrix(db=db, context=context)

    roles_query, _, grants_query, members_query = db.statements
    for statement in (roles_query, grants_query, members_query):
        assert "tenant_id" in sql(statement)
        assert context.tenant.id in params(statement)


def test_matrix_tells_platform_admins_they_may_edit_system_roles():
    db = FakeSession([[], [], [], []])

    output = get_matrix(db=db, context=make_context(superuser=True))

    assert output.can_edit_system_roles is True


# --- revoke ---------------------------------------------------------------


def test_revoke_requires_rbac_admin():
    db = FakeSession([])

    with pytest.raises(HTTPException) as denied:
        revoke_role_permission(uuid.uuid4(), uuid.uuid4(), db=db, context=make_context(role="member"))

    assert denied.value.status_code == 403
    assert db.statements == []


def test_revoke_deletes_the_grant_and_writes_history():
    context = make_context(role="admin")
    role, permission = make_role("Article Clerk"), make_permission("clients.read")
    grant = make_grant(role, permission)
    db = FakeSession([[role], [(grant, "clients.read")]])

    response = revoke_role_permission(role.id, grant.id, db=db, context=context)

    assert response.status_code == 204
    assert db.deleted == [grant]

    history = db.added_of(RbacHistory)[0]
    assert history.tenant_id == context.tenant.id
    assert history.event_type == "ROLE_PERMISSION_REVOKED"
    assert history.subject_reference == str(role.id)
    assert history.actor_reference == str(context.user.id)
    assert history.details_json == "clients.read"
    assert db.commits == 1


def test_revoke_looks_the_grant_up_inside_the_tenant_and_role():
    context = make_context()
    role = make_role("Article Clerk")
    db = FakeSession([[role], []])

    with pytest.raises(HTTPException) as missing:
        revoke_role_permission(role.id, uuid.uuid4(), db=db, context=context)

    assert missing.value.status_code == 404
    grant_query = sql(db.statements[1])
    assert "rbac_role_permissions.tenant_id" in grant_query
    assert "rbac_role_permissions.role_id" in grant_query
    assert context.tenant.id in params(db.statements[1])
    assert db.deleted == []


def test_revoke_on_a_role_of_another_tenant_is_not_found():
    db = FakeSession([[]])

    with pytest.raises(HTTPException) as missing:
        revoke_role_permission(uuid.uuid4(), uuid.uuid4(), db=db, context=make_context())

    assert missing.value.status_code == 404
    assert db.deleted == []


# --- system roles cannot be edited into lock-out ---------------------------


def test_tenant_admin_cannot_revoke_from_a_system_role():
    role = make_role("Partner", system=True)
    db = FakeSession([[role]])

    with pytest.raises(HTTPException) as denied:
        revoke_role_permission(role.id, uuid.uuid4(), db=db, context=make_context(role="owner"))

    assert denied.value.status_code == 403
    assert db.deleted == []
    assert db.commits == 0


def test_tenant_admin_cannot_grant_on_a_system_role():
    role = make_role("Partner", system=True)
    db = FakeSession([[role]])

    with pytest.raises(HTTPException) as denied:
        grant_role_permission(
            role.id,
            RbacRolePermissionCreate(permission_id=uuid.uuid4()),
            db=db,
            context=make_context(role="owner"),
        )

    assert denied.value.status_code == 403
    assert db.added == []


def test_tenant_admin_cannot_deactivate_a_system_role():
    role = make_role("Partner", system=True)
    db = FakeSession([[role]])

    with pytest.raises(HTTPException) as denied:
        update_role(role.id, RbacRoleUpdate(active=False), db=db, context=make_context(role="admin"))

    assert denied.value.status_code == 403
    assert role.active is True


def test_platform_admin_can_revoke_from_a_system_role():
    role, permission = make_role("Partner", system=True), make_permission("clients.read")
    grant = make_grant(role, permission)
    db = FakeSession([[role], [(grant, "clients.read")]])

    revoke_role_permission(role.id, grant.id, db=db, context=make_context(superuser=True))

    assert db.deleted == [grant]


# --- grant and update are audited ------------------------------------------


def test_grant_on_a_custom_role_records_the_actor():
    context = make_context()
    role, permission = make_role("Article Clerk"), make_permission("clients.read")
    db = FakeSession([[role], [permission]])

    grant_role_permission(
        role.id,
        RbacRolePermissionCreate(permission_id=permission.id),
        db=db,
        context=context,
    )

    grant = db.added_of(RbacRolePermission)[0]
    assert grant.tenant_id == context.tenant.id
    history = db.added_of(RbacHistory)[0]
    assert history.event_type == "ROLE_PERMISSION_GRANTED"
    assert history.actor_reference == str(context.user.id)


def test_deactivating_a_custom_role_is_recorded_in_history():
    role = make_role("Article Clerk")
    db = FakeSession([[role]])

    update_role(role.id, RbacRoleUpdate(active=False), db=db, context=make_context())

    assert role.active is False
    history = db.added_of(RbacHistory)[0]
    assert history.event_type == "ROLE_DEACTIVATED"
    assert '"active"' in history.details_json


def test_update_role_ignores_null_for_required_columns_and_skips_empty_history():
    role = make_role("Article Clerk")
    db = FakeSession([[role]])

    update_role(
        role.id,
        RbacRoleUpdate(role_name=None, active=None),
        db=db,
        context=make_context(),
    )

    assert role.role_name == "Article Clerk"
    assert role.active is True
    assert db.added_of(RbacHistory) == []
