"""Starred sub-screens (Round 3): pure rules - categories, due state, settings validation, routes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from pydantic import ValidationError

from app.modules.global_productivity.reference_registry import global_reference_registry
from app.modules.global_productivity.router import router
from app.modules.global_productivity.starred_center import StarredSettings, category_of, due_state


@pytest.mark.parametrize(
    ("record_type", "category"),
    [
        ("office.project", "project"),
        ("office.service_ticket", "ticket"),
        ("office.task", "task"),
        ("personal.task", "task"),
        ("legal.document", "document"),
        ("office.document_record", "document"),
        ("office.approval_request", "approval"),
        ("finance.recurring_definition", "recurring"),
        ("personal.note", "note"),
        ("office.client", "client"),
        ("personal.contact", "contact"),
        ("office.meeting", "calendar"),
        ("health.reminder", "reminder"),
        ("finance.goal", "goal"),
        ("personal.bookmark", "bookmark"),
        ("banking.transaction", "other"),
    ],
)
def test_category_of(record_type: str, category: str) -> None:
    assert category_of(record_type) == category


def test_due_state_uses_local_day() -> None:
    now = datetime(2026, 10, 26, 20, 0, tzinfo=UTC)  # 01:30 on 27 Oct in IST (tz_offset -330)
    assert due_state(None, True, now, 0) is None
    assert due_state(now - timedelta(days=1), False, now, 0) is None  # closed items are never overdue
    assert due_state(now - timedelta(hours=1), True, now, 0) == "due_today"
    assert due_state(now - timedelta(days=1), True, now, 0) == "overdue"
    assert due_state(now + timedelta(days=3), True, now, 0) == "due_soon"
    assert due_state(now + timedelta(days=30), True, now, 0) == "later"
    # 21:00 UTC on 26 Oct is 02:30 on 27 Oct in IST: "today" there, still "today" in UTC
    assert due_state(now + timedelta(hours=1), True, now, -330) == "due_today"
    # 10:00 UTC on 26 Oct is the previous local day in IST once it is 27 Oct there
    assert due_state(datetime(2026, 10, 26, 10, 0, tzinfo=UTC), True, now, -330) == "overdue"


def test_settings_defaults_and_validation() -> None:
    s = StarredSettings()
    assert s.default_sort == "recent" and s.retention_months == 12 and "tags" in s.columns
    with pytest.raises(ValidationError):
        StarredSettings(density="huge")
    with pytest.raises(ValidationError):
        StarredSettings(retention_months=5)
    with pytest.raises(ValidationError):
        StarredSettings(columns=["nope"])


def test_routes_and_record_types_registered() -> None:
    app = FastAPI()
    app.include_router(router)
    paths = {(m.upper(), path) for path, ops in app.openapi()["paths"].items() for m in ops}
    for method, path in (
        ("GET", "/global/starred-center"),
        ("POST", "/global/starred-center/stars/{star_id}/archive"),
        ("POST", "/global/starred-center/stars/{star_id}/restore"),
        ("POST", "/global/starred-center/archive/clear"),
        ("GET", "/global/starred-center/settings"),
        ("PUT", "/global/starred-center/settings"),
        ("DELETE", "/global/starred-center/settings"),
    ):
        assert (method, path) in paths
    for record_type in ("office.approval_request", "office.recurring_definition", "office.document_record"):
        assert global_reference_registry.known_record_type(record_type)
