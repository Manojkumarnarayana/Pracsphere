import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1 import compliance as compliance_api
from app.api.v1 import fixed_assets as fixed_assets_api
from app.api.v1 import work as work_api
from app.core.tenancy import TenantContext
from app.models.compliance_item_history import ComplianceItemHistory
from app.models.fixed_asset_history import FixedAssetHistory
from app.schemas.compliance import ComplianceItemUpdate
from app.schemas.fixed_assets import FixedAssetUpdate
from app.schemas.work import TaskApprovalCreate, TaskUpdate


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return self.value


class FakeDb:
    def __init__(self, *results):
        self.results = list(results)
        self.statements = []
        self.added = []

    def execute(self, statement):
        self.statements.append(statement)
        return FakeResult(self.results.pop(0) if self.results else None)

    def add(self, row):
        self.added.append(row)

    def commit(self):
        pass

    def refresh(self, row):
        pass


def make_context(role="member"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
        user=SimpleNamespace(id=uuid.uuid4(), full_name="Amit Sharma"),
    )


def make_task(**overrides):
    values = dict(
        id=uuid.uuid4(),
        assigned_to_user_id=uuid.uuid4(),
        status="OPEN",
        priority="NORMAL",
        review_status="NOT_REQUIRED",
        approval_status="PENDING",
        completed_at=None,
        notes=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def assert_tenant_scoped(db, context):
    for statement in db.statements:
        compiled = statement.compile()
        assert "tenant_id" in str(compiled)
        assert context.tenant.id in compiled.params.values()


# --- tasks --------------------------------------------------------------------


def test_reassigning_a_task_to_a_non_member_is_rejected():
    task = make_task()
    original = task.assigned_to_user_id
    db = FakeDb(task, None)

    with pytest.raises(HTTPException) as error:
        work_api.update_task(
            task_id=task.id,
            payload=TaskUpdate(assigned_to_user_id=uuid.uuid4()),
            db=db,
            context=make_context(),
        )

    assert error.value.status_code == 400
    assert task.assigned_to_user_id == original


def test_reassigning_a_task_to_a_member_checks_membership_in_the_tenant():
    context = make_context()
    task = make_task()
    assignee = uuid.uuid4()
    db = FakeDb(task, SimpleNamespace(user_id=assignee))

    work_api.update_task(
        task_id=task.id,
        payload=TaskUpdate(assigned_to_user_id=assignee),
        db=db,
        context=context,
    )

    assert task.assigned_to_user_id == assignee
    assert_tenant_scoped(db, context)


def test_completing_and_reopening_a_task_maintains_completed_at():
    task = make_task()

    work_api.update_task(task_id=task.id, payload=TaskUpdate(status="completed"), db=FakeDb(task), context=make_context())
    assert task.status == "COMPLETED"
    assert task.completed_at is not None

    work_api.update_task(task_id=task.id, payload=TaskUpdate(status="in_progress"), db=FakeDb(task), context=make_context())
    assert task.completed_at is None


def test_approval_decision_is_timestamped_by_the_server():
    context = make_context()
    task = make_task()
    db = FakeDb(task)

    work_api.create_task_approval(
        task_id=task.id,
        payload=TaskApprovalCreate(approval_status="changes_requested", comments="Fix the dates"),
        db=db,
        context=context,
    )

    approval = db.added[0]
    assert approval.approval_status == "CHANGES_REQUESTED"
    assert approval.approver_user_id == context.user.id
    assert approval.approved_at is not None
    assert task.approval_status == "CHANGES_REQUESTED"


def test_tenant_wide_approval_and_review_lists_are_tenant_scoped():
    context = make_context()
    db = FakeDb([], [])

    assert work_api.list_all_task_approvals(task_id=None, approval_status="pending", db=db, context=context) == []
    assert work_api.list_all_task_reviews(task_id=None, review_status=None, db=db, context=context) == []

    assert "task_approvals.tenant_id" in str(db.statements[0].compile())
    assert "task_reviews.tenant_id" in str(db.statements[1].compile())
    assert_tenant_scoped(db, context)


# --- fixed assets -------------------------------------------------------------


def make_asset(**overrides):
    values = dict(
        id=uuid.uuid4(),
        entity_id=uuid.uuid4(),
        status="ACTIVE",
        location="Mumbai",
        custodian_name="Priya K",
        disposal_date=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_changing_location_records_a_transfer_event():
    context = make_context("admin")
    asset = make_asset()
    db = FakeDb(asset)

    fixed_assets_api.update_fixed_asset(
        asset_id=asset.id,
        payload=FixedAssetUpdate(location="Pune"),
        db=db,
        context=context,
    )

    event = db.added[0]
    assert isinstance(event, FixedAssetHistory)
    assert event.event_type == "ASSET_TRANSFERRED"
    assert event.tenant_id == context.tenant.id
    assert event.notes == "Location: Mumbai -> Pune"


def test_disposal_records_a_status_change_without_a_transfer():
    asset = make_asset()
    db = FakeDb(asset)

    fixed_assets_api.update_fixed_asset(
        asset_id=asset.id,
        payload=FixedAssetUpdate(status="disposed", disposal_value=1000),
        db=db,
        context=make_context("admin"),
    )

    assert [event.event_type for event in db.added] == ["STATUS_CHANGED"]
    assert db.added[0].to_status == "DISPOSED"


def test_fixed_asset_writes_require_admin():
    with pytest.raises(HTTPException) as denied:
        fixed_assets_api.update_fixed_asset(
            asset_id=uuid.uuid4(),
            payload=FixedAssetUpdate(location="Pune"),
            db=FakeDb(),
            context=make_context("member"),
        )

    assert denied.value.status_code == 403


def test_asset_activity_is_tenant_scoped():
    context = make_context()
    db = FakeDb([])

    assert fixed_assets_api.list_fixed_asset_activity(entity_id=None, limit=10, db=db, context=context) == []

    text = str(db.statements[0].compile())
    assert "fixed_asset_history.tenant_id" in text and "fixed_assets.tenant_id" in text
    assert_tenant_scoped(db, context)


# --- compliance items ---------------------------------------------------------


def make_item(**overrides):
    values = dict(
        id=uuid.uuid4(),
        status="IN_PROGRESS",
        priority="HIGH",
        owner_user_id=None,
        completed_date=None,
        due_date=None,
        notes=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_completing_an_item_dates_it_and_audits_the_actor():
    context = make_context("admin")
    item = make_item()
    db = FakeDb(item)

    compliance_api.update_item(
        item_id=item.id,
        payload=ComplianceItemUpdate(status="completed"),
        db=db,
        context=context,
    )

    assert item.completed_date is not None
    event = db.added[0]
    assert isinstance(event, ComplianceItemHistory)
    assert (event.event_type, event.to_status, event.changed_by_id) == (
        "STATUS_CHANGED",
        "COMPLETED",
        context.user.id,
    )


def test_assigning_an_owner_outside_the_tenant_is_rejected():
    item = make_item()
    db = FakeDb(item, None)

    with pytest.raises(HTTPException) as error:
        compliance_api.update_item(
            item_id=item.id,
            payload=ComplianceItemUpdate(owner_user_id=uuid.uuid4()),
            db=db,
            context=make_context("admin"),
        )

    assert error.value.status_code == 400
    assert item.owner_user_id is None


def test_assigning_an_owner_is_recorded_in_the_item_history():
    context = make_context("admin")
    item = make_item()
    owner = uuid.uuid4()
    db = FakeDb(item, SimpleNamespace(user_id=owner))

    compliance_api.update_item(
        item_id=item.id,
        payload=ComplianceItemUpdate(owner_user_id=owner),
        db=db,
        context=context,
    )

    assert item.owner_user_id == owner
    assert [event.event_type for event in db.added] == ["OWNER_CHANGED"]
    assert_tenant_scoped(db, context)
