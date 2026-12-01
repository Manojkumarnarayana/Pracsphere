import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.access import list_login_history
from app.schemas.access import LoginHistoryRead
from tests.access_slice_fakes import FakeSession, make_context, params, sql

NOW = datetime.now(timezone.utc)


def call(db, context, **overrides):
    arguments = dict(
        user_id=None,
        session_status=None,
        date_from=None,
        date_to=None,
        limit=200,
    )
    arguments.update(overrides)
    return list_login_history(db=db, context=context, **arguments)


def make_row(*, revoked_at=None, expires_at=None, created_at=None):
    return SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        full_name="Asha Rao",
        email="asha@example.test",
        created_at=created_at or NOW - timedelta(hours=1),
        ip_address="203.0.113.10",
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/129.0",
        expires_at=expires_at or NOW + timedelta(days=7),
        revoked_at=revoked_at,
    )


def test_login_history_requires_access_admin():
    db = FakeSession([])

    with pytest.raises(HTTPException) as denied:
        call(db, make_context(role="member"))

    assert denied.value.status_code == 403
    assert db.statements == []


def test_login_history_is_limited_to_members_of_the_active_tenant():
    context = make_context()
    db = FakeSession([[]])

    call(db, context)

    query = sql(db.statements[0])
    assert "JOIN tenant_memberships" in query
    assert "tenant_memberships.tenant_id" in query
    assert context.tenant.id in params(db.statements[0])


def test_login_history_never_selects_or_returns_token_hashes():
    db = FakeSession([[make_row()]])

    output = call(db, make_context())

    assert "refresh_token_hash" not in sql(db.statements[0])
    assert "password_hash" not in sql(db.statements[0])
    assert "refresh_token_hash" not in LoginHistoryRead.model_fields
    assert "refresh_token_hash" not in output[0].model_dump()


def test_login_history_derives_session_status():
    rows = [
        make_row(),
        make_row(revoked_at=NOW - timedelta(minutes=5)),
        make_row(expires_at=NOW - timedelta(days=1)),
        # Naive timestamps (as written by datetime.utcnow) are treated as UTC.
        make_row(expires_at=(NOW - timedelta(days=1)).replace(tzinfo=None)),
    ]
    db = FakeSession([rows])

    output = call(db, make_context())

    assert [row.status for row in output] == ["ACTIVE", "ENDED", "EXPIRED", "EXPIRED"]
    assert output[1].ended_at == rows[1].revoked_at
    assert output[0].ip_address == "203.0.113.10"


def test_login_history_applies_filters_and_limit():
    context = make_context()
    user_id = uuid.uuid4()
    db = FakeSession([[]])

    call(
        db,
        context,
        user_id=user_id,
        session_status="active",
        date_from=date(2026, 9, 1),
        date_to=date(2026, 9, 30),
        limit=50,
    )

    query = sql(db.statements[0])
    values = list(params(db.statements[0]))
    assert "auth_sessions.user_id =" in query
    assert "auth_sessions.revoked_at IS NULL" in query
    assert "LIMIT" in query
    assert user_id in values
    assert 50 in values
    # date_to is inclusive: the upper bound is the start of the following day.
    assert datetime(2026, 10, 1, tzinfo=timezone.utc) in values


def test_login_history_rejects_unknown_status():
    db = FakeSession([])

    with pytest.raises(HTTPException) as invalid:
        call(db, make_context(), session_status="bogus")

    assert invalid.value.status_code == 400
    assert db.statements == []
