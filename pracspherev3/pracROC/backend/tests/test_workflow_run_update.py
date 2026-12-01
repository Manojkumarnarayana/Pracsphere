"""Workflow runs can be cancelled, closed or reopened manually, along allowed transitions."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.work import update_workflow_run
from app.core.tenancy import TenantContext
from app.schemas.work import WorkflowRunUpdate


class FakeResult:
    def __init__(self, row):
        self._row = row

    def scalar_one_or_none(self):
        return self._row


class FakeSession:
    def __init__(self, row):
        self._row = row
        self.commits = 0

    def execute(self, statement):
        return FakeResult(self._row)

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


def run(status="RUNNING"):
    return SimpleNamespace(id=uuid.uuid4(), status=status, completed_at=None, notes=None)


def test_cancelling_a_running_run_closes_it():
    row = run()
    result = update_workflow_run(row.id, WorkflowRunUpdate(status="cancelled", notes="Duplicate run"), FakeSession(row), context())
    assert result.status == "CANCELLED"
    assert result.completed_at is not None
    assert result.notes == "Duplicate run"


def test_failed_run_can_be_reopened():
    row = run("FAILED")
    row.completed_at = object()
    result = update_workflow_run(row.id, WorkflowRunUpdate(status="RUNNING"), FakeSession(row), context())
    assert result.status == "RUNNING"
    assert result.completed_at is None


def test_completed_run_cannot_be_reopened():
    row = run("COMPLETED")
    db = FakeSession(row)
    with pytest.raises(HTTPException) as error:
        update_workflow_run(row.id, WorkflowRunUpdate(status="RUNNING"), db, context())
    assert error.value.status_code == 409
    assert db.commits == 0


def test_missing_run_and_non_admin():
    with pytest.raises(HTTPException) as missing:
        update_workflow_run(uuid.uuid4(), WorkflowRunUpdate(status="CANCELLED"), FakeSession(None), context())
    assert missing.value.status_code == 404
    with pytest.raises(HTTPException) as forbidden:
        update_workflow_run(uuid.uuid4(), WorkflowRunUpdate(status="CANCELLED"), FakeSession(run()), context("member"))
    assert forbidden.value.status_code == 403
