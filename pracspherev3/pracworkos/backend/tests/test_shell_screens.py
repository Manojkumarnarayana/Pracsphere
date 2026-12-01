"""Shell screens (Home, My Work, Today, Calendar, Starred, Notifications) + inbox extensions."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.global_productivity.producers import notify_assignment
from app.modules.global_productivity.schemas import InboxConvert, InboxCreate, InboxUpdate
from app.modules.shell_screens import router as shell_router
from app.modules.shell_screens import service
from app.shared.testing import FakeSession, build_test_client


def test_route_table() -> None:
    client = build_test_client(shell_router.router)
    paths = client.get("/openapi.json").json()["paths"]
    for path in ("home", "my-work", "today", "calendar", "starred", "notifications"):
        assert f"/api/v1/shell/{path}" in paths


@pytest.mark.parametrize(
    "path,params",
    [
        ("/api/v1/shell/home", {}),
        ("/api/v1/shell/my-work", {"day": "2026-10-08", "kind": "bogus"}),
        ("/api/v1/shell/my-work", {"day": "2026-10-08", "tz_offset": 9999}),
        ("/api/v1/shell/starred", {"type": "bogus"}),
        ("/api/v1/shell/notifications", {"day": "2026-10-08", "category": "nope"}),
    ],
)
def test_query_validation_returns_422(path: str, params: dict) -> None:
    assert build_test_client(shell_router.router).get(path, params=params).status_code == 422


def test_day_bounds_respects_client_timezone() -> None:
    start, end = service.day_bounds(date(2026, 10, 8), -330)  # IST (UTC+5:30)
    assert start == datetime(2026, 10, 7, 18, 30, tzinfo=UTC)
    assert end - start == (end - start).__class__(days=1)


@pytest.mark.parametrize(
    "notification_type,category",
    [
        ("task.assigned", "assignments"),
        ("comment.mention", "mentions"),
        ("comment.created", "comments"),
        ("approval.requested", "approvals"),
        ("reminder.upcoming", "reminders"),
        ("system.summary", "system"),
        ("document.uploaded", "updates"),
        ("", "updates"),
    ],
)
def test_notification_category(notification_type: str, category: str) -> None:
    assert service.notification_category(notification_type) == category


def test_progress_defaults_follow_status() -> None:
    assert service.STATUS_PROGRESS["DONE"] == 100 and service.STATUS_PROGRESS["TODO"] == 0


def test_notify_assignment_skips_self_and_unassigned() -> None:
    session = FakeSession()
    actor = uuid4()
    kwargs = dict(workspace_id=uuid4(), kind="task", record_type="office.task", record_id=uuid4(), title="T", route="/x")
    notify_assignment(session, actor_id=actor, assignee_id=actor, **kwargs)
    notify_assignment(session, actor_id=actor, assignee_id=None, **kwargs)
    assert session.added == []
    other = uuid4()
    notify_assignment(session, actor_id=actor, assignee_id=other, **kwargs)
    assert len(session.added) == 1
    row = session.added[0]
    assert row.user_id == other and row.notification_type == "task.assigned"
    assert row.dedupe_key.startswith("assign:office.task:")


def test_inbox_schemas_clean_tags_and_validate_convert() -> None:
    assert InboxCreate(title="x", tags=[" GST ", "GST", "", "Urgent"]).tags == ["GST", "Urgent"]
    assert InboxUpdate(needs_triage=False).model_dump(exclude_unset=True) == {"needs_triage": False}
    assert InboxConvert(target="ticket").workspace_id is None
    with pytest.raises(ValidationError):
        InboxConvert(target="project")
