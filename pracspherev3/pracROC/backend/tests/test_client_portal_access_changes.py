"""Portal users' company access can be edited or removed; every change is kept in their activity."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.client_portal import delete_entity_access, update_entity_access
from app.core.tenancy import TenantContext
from app.models.client_portal_activity import ClientPortalActivity
from app.schemas.client_portal import ClientPortalEntityAccessUpdate, ClientPortalUserUpdate


class FakeResult:
    def __init__(self, row):
        self._row = row

    def scalar_one_or_none(self):
        return self._row


class FakeSession:
    """Answers each execute() with the next queued row: the portal user, then the access grant."""

    def __init__(self, *rows):
        self._rows = list(rows)
        self.added = []
        self.deleted = []
        self.commits = 0

    def execute(self, statement):
        return FakeResult(self._rows.pop(0))

    def add(self, row):
        self.added.append(row)

    def delete(self, row):
        self.deleted.append(row)

    def commit(self):
        self.commits += 1

    def refresh(self, row):
        pass


def context(role="owner"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
        user=SimpleNamespace(id=uuid.uuid4(), full_name="Asha", email="asha@example.com"),
    )


def access():
    return SimpleNamespace(id=uuid.uuid4(), entity_id=uuid.uuid4(), can_view_filings=True, can_view_billing=False, can_message=True)


def activities(db):
    return [row for row in db.added if isinstance(row, ClientPortalActivity)]


def test_update_changes_flags_and_logs_them():
    grant = access()
    db = FakeSession(SimpleNamespace(id=uuid.uuid4()), grant)
    result = update_entity_access(uuid.uuid4(), grant.id, ClientPortalEntityAccessUpdate(can_view_billing=True, can_message=True), db, context())
    assert result.can_view_billing is True
    logged = activities(db)
    assert len(logged) == 1 and logged[0].activity_type == "ACCESS_UPDATED"
    assert logged[0].notes == "Billing allowed"
    assert logged[0].related_reference_id == str(grant.entity_id)


def test_update_without_changes_logs_nothing():
    grant = access()
    db = FakeSession(SimpleNamespace(id=uuid.uuid4()), grant)
    update_entity_access(uuid.uuid4(), grant.id, ClientPortalEntityAccessUpdate(can_view_filings=True), db, context())
    assert activities(db) == []


def test_delete_removes_the_grant_and_logs_it():
    grant = access()
    db = FakeSession(SimpleNamespace(id=uuid.uuid4()), grant)
    delete_entity_access(uuid.uuid4(), grant.id, db, context())
    assert db.deleted == [grant]
    assert activities(db)[0].activity_type == "ACCESS_REMOVED"
    assert db.commits == 1


def test_missing_grant_and_non_admin():
    with pytest.raises(HTTPException) as missing:
        delete_entity_access(uuid.uuid4(), uuid.uuid4(), FakeSession(SimpleNamespace(id=uuid.uuid4()), None), context())
    assert missing.value.status_code == 404
    with pytest.raises(HTTPException) as forbidden:
        delete_entity_access(uuid.uuid4(), uuid.uuid4(), FakeSession(), context("member"))
    assert forbidden.value.status_code == 403


def test_invitation_can_be_restamped():
    assert ClientPortalUserUpdate(invited_at="2026-10-05T10:00:00Z").model_dump(exclude_unset=True).keys() == {"invited_at"}
