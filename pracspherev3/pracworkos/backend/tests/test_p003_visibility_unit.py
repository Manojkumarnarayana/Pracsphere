"""gap1 P0-03: unit tests of the visibility rule and the privacy helpers (no database)."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql

from app.modules.office_core.models import Job, Task
from app.modules.prachub.outbox import _label
from app.modules.search_discovery import service as search_service
from app.modules.travel_screens.privacy import TripDocumentUpdate, is_masked, mask_number
from app.shared import visibility as vis

ME = uuid4()


def _job(level: str, *, assignee=None, creator=None):
    return SimpleNamespace(confidentiality=level, assigned_to_user_id=assignee, created_by_user_id=creator or uuid4())


@pytest.mark.parametrize(
    ("level", "viewer", "flags", "expected"),
    [
        ("NORMAL", vis.Viewer(ME), {"named": False, "workspace_member": True, "workspace_admin": False}, True),
        ("NORMAL", vis.Viewer(ME), {"named": False, "workspace_member": False, "workspace_admin": False}, False),
        ("NORMAL", vis.Viewer(ME, org_admin=True), {"named": False, "workspace_member": False, "workspace_admin": False}, True),
        ("PRIVATE", vis.Viewer(ME), {"named": False, "workspace_member": True, "workspace_admin": False}, False),
        ("PRIVATE", vis.Viewer(ME), {"named": True, "workspace_member": True, "workspace_admin": False}, True),
        ("PRIVATE", vis.Viewer(ME), {"named": False, "workspace_member": True, "workspace_admin": True}, True),
        ("PRIVATE", vis.Viewer(ME, org_admin=True), {"named": False, "workspace_member": False, "workspace_admin": False}, True),
        ("LEGAL_CONFIDENTIAL", vis.Viewer(ME, org_admin=True), {"named": False, "workspace_member": True, "workspace_admin": True}, False),
        ("LEGAL_CONFIDENTIAL", vis.Viewer(ME), {"named": True, "workspace_member": True, "workspace_admin": False}, True),
        ("LEGAL_CONFIDENTIAL", vis.Viewer(ME), {"named": True, "workspace_member": False, "workspace_admin": False}, False),
        ("LEGAL_CONFIDENTIAL", vis.Viewer(ME, exclude_legal=True), {"named": True, "workspace_member": True, "workspace_admin": False}, False),
    ],
)
def test_can_see_job_row_matrix(level, viewer, flags, expected) -> None:
    assert vis.can_see_job_row(_job(level), viewer, **flags) is expected


def test_assignee_sees_restricted_jobs() -> None:
    job = _job("LEGAL_CONFIDENTIAL", assignee=ME)
    assert vis.can_see_job_row(job, vis.Viewer(ME), named=False, workspace_member=True, workspace_admin=False)


def _sql(statement) -> str:
    return str(statement.compile(dialect=postgresql.dialect()))


def test_job_predicate_covers_levels_named_members_and_membership() -> None:
    sql = _sql(select(Job.id).where(vis.job_predicate(Job, vis.Viewer(ME))))
    assert "office_job_access_members" in sql and "memberships" in sql and "confidentiality" in sql
    admin_sql = _sql(select(Job.id).where(vis.job_predicate(Job, vis.Viewer(ME, org_admin=True))))
    assert "memberships" not in admin_sql  # administrators are not limited to their own workspaces


def test_criteria_are_built_for_every_covered_model() -> None:
    child_tables = {m.__tablename__ for m in vis._job_child_models()}
    assert {"jobs_job_meta", "jobs_checklist_items", "jobs_activity", "office_job_access_members", "jobs_job_cards"} <= child_tables
    # Job + client/project/ticket/recurring + task + approval request + every job child.
    assert len(vis.criteria_for(vis.Viewer(ME))) == 1 + 4 + 1 + 1 + len(child_tables)


def test_no_viewer_means_system_context() -> None:
    token = vis.bind_viewer(None)
    try:
        assert vis.current_viewer() is None
    finally:
        vis.reset_viewer(token)


def test_bound_principal_without_viewer_is_a_non_admin() -> None:
    from app.core.request_context import bind_tenant_context, reset_tenant_context

    tokens = bind_tenant_context(organization_id=uuid4(), principal_id=ME)
    try:
        viewer = vis.current_viewer()
        assert viewer is not None and viewer.user_id == ME and viewer.org_admin is False
    finally:
        reset_tenant_context(tokens)


def test_hook_applies_to_counts_and_respects_system_option() -> None:
    """The do_orm_execute hook adds the criteria; ``pw_visibility=system`` (numbering) opts out."""

    class State:
        is_select = True

        def __init__(self, options):
            self.execution_options = options
            self.statement = select(func.count(Job.id))

    token = vis.bind_viewer(vis.Viewer(ME))
    try:
        filtered, system = State({}), State({vis.OPTION: vis.SYSTEM})
        vis._apply_visibility(filtered)
        vis._apply_visibility(system)
    finally:
        vis.reset_viewer(token)
    assert len(filtered.statement._with_options) > 0
    assert len(system.statement._with_options) == 0
    assert "office_job_access_members" in _sql(filtered.statement)


def test_outbox_never_sends_a_confidential_title() -> None:
    open_job = SimpleNamespace(title="GST return", confidentiality="NORMAL", reference_code="JOB-1")
    legal = SimpleNamespace(title="Notice reply for client", confidentiality="LEGAL_CONFIDENTIAL", reference_code="JOB-2")
    assert _label(open_job) == "GST return"
    assert _label(legal) == "Confidential job JOB-2"


def test_mask_number_keeps_only_the_last_four() -> None:
    assert mask_number("AB1234567") == "•••• 4567"
    assert mask_number("123") == "••••"
    assert mask_number(None) is None
    assert is_masked(mask_number("AB1234567"))


def test_masked_value_is_dropped_from_an_update_body() -> None:
    body = TripDocumentUpdate.model_validate({"document_number": "•••• 4567", "notes": "x"})
    assert "document_number" not in body.model_dump(exclude_unset=True)
    real = TripDocumentUpdate.model_validate({"document_number": "NEW123"})
    assert real.model_dump(exclude_unset=True)["document_number"] == "NEW123"


class _FlagSession:
    def __init__(self, flag):
        self.flag = flag

    async def execute(self, _statement):
        return SimpleNamespace(scalar_one_or_none=lambda: self.flag)


@pytest.mark.asyncio
async def test_journal_entries_marked_private_never_reach_global_search() -> None:
    from app.modules.personal_library.constants import PERSONAL_JOURNAL_RECORD_TYPE

    assert await search_service.excluded_from_search(_FlagSession(True), PERSONAL_JOURNAL_RECORD_TYPE, uuid4())
    assert await search_service.excluded_from_search(_FlagSession(None), PERSONAL_JOURNAL_RECORD_TYPE, uuid4())
    assert not await search_service.excluded_from_search(_FlagSession(False), PERSONAL_JOURNAL_RECORD_TYPE, uuid4())
    assert not await search_service.excluded_from_search(_FlagSession(True), "office.task", uuid4())
