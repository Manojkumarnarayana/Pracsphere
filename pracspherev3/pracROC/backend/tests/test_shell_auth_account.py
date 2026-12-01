from datetime import timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from app.api.v1 import auth
from app.core.security import hash_opaque_token, verify_password
from app.models.password_reset import PasswordResetToken
from app.models.security_audit_event import SecurityAuditEvent
from app.schemas.auth import (
    ChangePasswordRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    ProfileUpdate,
    SessionLookup,
)
from shell_testing import (
    NEW_PASSWORD,
    OLD_PASSWORD,
    make_auth_session,
    make_membership,
    make_request,
    make_reset_token,
    make_session,
    make_tenant,
    make_user,
    utcnow,
)


@pytest.fixture
def db():
    session = make_session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def fresh_limiters():
    limiters = (
        auth.password_reset_limiter,
        auth.password_reset_confirm_limiter,
        auth.password_change_limiter,
    )
    for limiter in limiters:
        limiter.clear()
    yield
    for limiter in limiters:
        limiter.clear()


def audit_events(db, event_type):
    return db.execute(
        select(SecurityAuditEvent).where(SecurityAuditEvent.event_type == event_type)
    ).scalars().all()


def confirm(db, token, password=NEW_PASSWORD, host="203.0.113.10"):
    return auth.password_reset_confirm(
        payload=PasswordResetConfirm(token=token, new_password=password),
        request=make_request(host),
        db=db,
    )


# --- password reset: confirm ---------------------------------------------


def test_reset_confirm_sets_the_password_and_consumes_the_token(db):
    user = make_user(db, "amit@example.com")
    reset, raw_token = make_reset_token(db, user)

    response = confirm(db, raw_token)

    assert response["status"] == "password_reset"
    db.refresh(user)
    db.refresh(reset)
    assert verify_password(NEW_PASSWORD, user.password_hash)
    assert not verify_password(OLD_PASSWORD, user.password_hash)
    assert reset.used_at is not None


def test_reset_confirm_matches_how_the_request_endpoint_stores_the_token(db, monkeypatch):
    user = make_user(db, "amit@example.com")
    issued = []
    real_generate = auth.generate_opaque_token

    def capture():
        token = real_generate()
        issued.append(token)
        return token

    monkeypatch.setattr(auth, "generate_opaque_token", capture)

    accepted = auth.password_reset_request(
        payload=PasswordResetRequest(email="amit@example.com"),
        request=make_request(),
        db=db,
    )

    # Only the hash is stored; the raw token never reaches the database or the response.
    stored = db.execute(select(PasswordResetToken)).scalar_one()
    assert stored.token_hash == hash_opaque_token(issued[0])
    assert issued[0] not in str(accepted)

    assert confirm(db, issued[0])["status"] == "password_reset"
    db.refresh(user)
    assert verify_password(NEW_PASSWORD, user.password_hash)


def test_reset_request_response_is_identical_for_unknown_accounts(db):
    make_user(db, "amit@example.com")

    known = auth.password_reset_request(
        payload=PasswordResetRequest(email="amit@example.com"),
        request=make_request(),
        db=db,
    )
    unknown = auth.password_reset_request(
        payload=PasswordResetRequest(email="nobody@example.com"),
        request=make_request(),
        db=db,
    )

    assert known == unknown


def test_reset_confirm_revokes_every_session_and_other_reset_links(db):
    user = make_user(db, "amit@example.com")
    other = make_user(db, "priya@example.com")
    session_one, _ = make_auth_session(db, user)
    session_two, _ = make_auth_session(db, user)
    other_session, _ = make_auth_session(db, other)
    _, raw_token = make_reset_token(db, user)
    older_link, older_raw = make_reset_token(db, user)
    other_link, _ = make_reset_token(db, other)

    confirm(db, raw_token)

    for row in (session_one, session_two, other_session, older_link, other_link):
        db.refresh(row)
    assert session_one.revoked_at is not None
    assert session_two.revoked_at is not None
    assert older_link.used_at is not None
    # Another account is untouched.
    assert other_session.revoked_at is None
    assert other_link.used_at is None

    # The retired link no longer works.
    with pytest.raises(HTTPException) as rejected:
        confirm(db, older_raw, host="203.0.113.11")
    assert rejected.value.status_code == 400


def test_reset_confirm_cannot_be_replayed(db):
    user = make_user(db, "amit@example.com")
    _, raw_token = make_reset_token(db, user)

    confirm(db, raw_token)

    with pytest.raises(HTTPException) as replay:
        confirm(db, raw_token, password="Another-Passw0rd!")

    assert replay.value.status_code == 400
    db.refresh(user)
    assert verify_password(NEW_PASSWORD, user.password_hash)


def test_reset_confirm_rejects_every_unusable_link_with_the_same_response(db):
    user = make_user(db, "amit@example.com")
    disabled = make_user(db, "left@example.com", is_active=False)
    _, expired = make_reset_token(db, user, expires_in_minutes=-1)
    _, used = make_reset_token(db, user, used=True)
    _, disabled_account = make_reset_token(db, disabled)

    failures = []
    for index, token in enumerate(["not-a-real-token", expired, used, disabled_account]):
        with pytest.raises(HTTPException) as rejected:
            confirm(db, token, host=f"203.0.113.{20 + index}")
        failures.append((rejected.value.status_code, rejected.value.detail))

    # Unknown, expired, used and disabled-account links are indistinguishable.
    assert set(failures) == {(400, auth.INVALID_RESET_LINK_DETAIL)}

    db.refresh(user)
    db.refresh(disabled)
    assert verify_password(OLD_PASSWORD, user.password_hash)
    assert verify_password(OLD_PASSWORD, disabled.password_hash)
    assert audit_events(db, "PASSWORD_RESET_COMPLETED") == []


def test_reset_confirm_is_rate_limited_per_client(db):
    limit = auth.password_reset_confirm_limiter.max_attempts

    for _ in range(limit):
        with pytest.raises(HTTPException) as rejected:
            confirm(db, "guess")
        assert rejected.value.status_code == 400

    user = make_user(db, "amit@example.com")
    _, raw_token = make_reset_token(db, user)

    # Even a valid token is refused once the client is throttled...
    with pytest.raises(HTTPException) as throttled:
        confirm(db, raw_token)
    assert throttled.value.status_code == 429
    assert int(throttled.value.headers["Retry-After"]) > 0

    # ...and another client is not affected.
    assert confirm(db, raw_token, host="198.51.100.7")["status"] == "password_reset"


def test_reset_confirm_is_audited_per_tenant_without_secrets(db):
    user = make_user(db, "amit@example.com")
    tenant_one = make_tenant(db, "Alpha")
    tenant_two = make_tenant(db, "Beta")
    make_membership(db, tenant_one, user)
    make_membership(db, tenant_two, user)
    make_membership(db, make_tenant(db, "Former"), user, is_active=False)
    _, raw_token = make_reset_token(db, user)

    confirm(db, raw_token)

    events = audit_events(db, "PASSWORD_RESET_COMPLETED")
    assert {event.tenant_id for event in events} == {tenant_one.id, tenant_two.id}

    db.refresh(user)
    for event in events:
        assert event.actor_reference == "amit@example.com"
        assert event.outcome == "SUCCESS"
        recorded = " ".join(
            str(getattr(event, column.name))
            for column in SecurityAuditEvent.__table__.columns
        )
        assert raw_token not in recorded
        assert NEW_PASSWORD not in recorded
        assert user.password_hash not in recorded


@pytest.mark.parametrize(
    "weak",
    ["short1!", "alllowercase1!", "ALLUPPERCASE1!", "NoDigitsHere!", "NoSpecial123", "Aa1!" + "x" * 80],
)
def test_new_passwords_must_meet_the_policy(weak):
    with pytest.raises(ValidationError):
        PasswordResetConfirm(token="token", new_password=weak)

    with pytest.raises(ValidationError):
        ChangePasswordRequest(current_password=OLD_PASSWORD, new_password=weak)


# --- change password ------------------------------------------------------


def change(db, user, current=OLD_PASSWORD, new=NEW_PASSWORD, refresh_token=None):
    return auth.change_password(
        payload=ChangePasswordRequest(
            current_password=current,
            new_password=new,
            refresh_token=refresh_token,
        ),
        request=make_request(),
        db=db,
        current_user=user,
    )


def test_change_password_requires_the_current_password(db):
    user = make_user(db, "amit@example.com")
    tenant = make_tenant(db, "Alpha")
    make_membership(db, tenant, user)
    session, _ = make_auth_session(db, user)

    with pytest.raises(HTTPException) as rejected:
        change(db, user, current="Wrong-Passw0rd!")

    assert rejected.value.status_code == 400
    db.refresh(user)
    db.refresh(session)
    assert verify_password(OLD_PASSWORD, user.password_hash)
    assert session.revoked_at is None

    failed = audit_events(db, "PASSWORD_CHANGE_FAILED")
    assert [event.outcome for event in failed] == ["FAILURE"]
    assert audit_events(db, "PASSWORD_CHANGED") == []


def test_change_password_locks_out_repeated_wrong_guesses(db):
    user = make_user(db, "amit@example.com")
    limit = auth.password_change_limiter.max_attempts

    for _ in range(limit):
        with pytest.raises(HTTPException) as rejected:
            change(db, user, current="Wrong-Passw0rd!")
        assert rejected.value.status_code == 400

    # The right password is refused too while the account is throttled.
    with pytest.raises(HTTPException) as throttled:
        change(db, user)
    assert throttled.value.status_code == 429

    db.refresh(user)
    assert verify_password(OLD_PASSWORD, user.password_hash)


def test_change_password_keeps_only_the_callers_session(db):
    user = make_user(db, "amit@example.com")
    other = make_user(db, "priya@example.com")
    tenant = make_tenant(db, "Alpha")
    make_membership(db, tenant, user)
    current, current_token = make_auth_session(db, user)
    elsewhere, _ = make_auth_session(db, user)
    other_session, _ = make_auth_session(db, other)
    pending_reset, _ = make_reset_token(db, user)

    response = change(db, user, refresh_token=current_token)

    assert response == {"status": "password_changed", "sessions_revoked": 1}
    for row in (user, current, elsewhere, other_session, pending_reset):
        db.refresh(row)
    assert verify_password(NEW_PASSWORD, user.password_hash)
    assert current.revoked_at is None
    assert elsewhere.revoked_at is not None
    assert other_session.revoked_at is None
    # A reset link issued before the change dies with the old password.
    assert pending_reset.used_at is not None

    changed = audit_events(db, "PASSWORD_CHANGED")
    assert [event.tenant_id for event in changed] == [tenant.id]


def test_change_password_without_a_refresh_token_revokes_every_session(db):
    user = make_user(db, "amit@example.com")
    first, _ = make_auth_session(db, user)
    second, _ = make_auth_session(db, user)

    response = change(db, user)

    assert response["sessions_revoked"] == 2
    db.refresh(first)
    db.refresh(second)
    assert first.revoked_at is not None
    assert second.revoked_at is not None


def test_another_accounts_refresh_token_spares_no_session(db):
    user = make_user(db, "amit@example.com")
    other = make_user(db, "priya@example.com")
    mine, _ = make_auth_session(db, user)
    theirs, their_token = make_auth_session(db, other)

    change(db, user, refresh_token=their_token)

    db.refresh(mine)
    db.refresh(theirs)
    assert mine.revoked_at is not None
    assert theirs.revoked_at is None


def test_change_password_rejects_reusing_the_current_password(db):
    user = make_user(db, "amit@example.com")

    with pytest.raises(HTTPException) as rejected:
        change(db, user, new=OLD_PASSWORD)

    assert rejected.value.status_code == 400


# --- profile --------------------------------------------------------------


def test_profile_update_changes_the_name_and_audits_before_and_after(db):
    user = make_user(db, "amit@example.com", full_name="Amit S")
    tenant = make_tenant(db, "Alpha")
    make_membership(db, tenant, user)

    updated = auth.update_me(
        payload=ProfileUpdate(full_name="  Amit Sharma  "),
        request=make_request(),
        db=db,
        current_user=user,
    )

    assert updated.full_name == "Amit Sharma"
    assert updated.email == "amit@example.com"

    (event,) = audit_events(db, "PROFILE_UPDATED")
    assert event.tenant_id == tenant.id
    assert "Amit S" in event.before_json
    assert "Amit Sharma" in event.after_json


def test_profile_update_cannot_change_the_email_or_privileges():
    for forbidden in ({"email": "new@example.com"}, {"is_superuser": True}, {"is_active": False}):
        with pytest.raises(ValidationError):
            ProfileUpdate(full_name="Amit Sharma", **forbidden)


def test_unchanged_profile_is_not_audited(db):
    user = make_user(db, "amit@example.com", full_name="Amit Sharma")
    make_membership(db, make_tenant(db, "Alpha"), user)

    auth.update_me(
        payload=ProfileUpdate(full_name="Amit Sharma"),
        request=make_request(),
        db=db,
        current_user=user,
    )

    assert audit_events(db, "PROFILE_UPDATED") == []


# --- sessions -------------------------------------------------------------


def test_sessions_list_shows_only_the_callers_sessions(db):
    user = make_user(db, "amit@example.com")
    other = make_user(db, "priya@example.com")
    active, _ = make_auth_session(db, user)
    expired, _ = make_auth_session(db, user)
    expired.expires_at = utcnow() - timedelta(days=1)
    make_auth_session(db, other)
    db.flush()

    sessions = auth.list_sessions(db=db, current_user=user)

    assert {session.id for session in sessions} == {active.id, expired.id}
    assert {session.id: session.is_active for session in sessions} == {
        active.id: True,
        expired.id: False,
    }


def test_a_session_of_another_account_cannot_be_revoked_or_identified(db):
    user = make_user(db, "amit@example.com")
    other = make_user(db, "priya@example.com")
    theirs, their_token = make_auth_session(db, other)

    with pytest.raises(HTTPException) as revoke:
        auth.revoke_session(
            session_id=theirs.id,
            request=make_request(),
            db=db,
            current_user=user,
        )
    assert revoke.value.status_code == 404

    with pytest.raises(HTTPException) as lookup:
        auth.current_session(
            payload=SessionLookup(refresh_token=their_token),
            db=db,
            current_user=user,
        )
    assert lookup.value.status_code == 404

    db.refresh(theirs)
    assert theirs.revoked_at is None


def test_own_session_can_be_identified_and_revoked(db):
    user = make_user(db, "amit@example.com")
    mine, my_token = make_auth_session(db, user)

    found = auth.current_session(
        payload=SessionLookup(refresh_token=my_token),
        db=db,
        current_user=user,
    )
    assert found.id == mine.id
    assert found.is_active is True

    revoked = auth.revoke_session(
        session_id=mine.id,
        request=make_request(),
        db=db,
        current_user=user,
    )
    assert revoked.is_active is False
    db.refresh(mine)
    assert mine.revoked_at is not None


def test_reset_request_emails_the_one_time_link_in_local_mode(db, monkeypatch):
    make_user(db, "amit@example.com")
    sent = []
    monkeypatch.setattr(auth, "send_password_reset_email", lambda email, token, expires_at: sent.append((email, token, expires_at)) or "logged")

    auth.password_reset_request(payload=PasswordResetRequest(email="amit@example.com"), request=make_request(), db=db)

    (email, token, expires_at), = sent
    stored = db.execute(select(PasswordResetToken)).scalar_one()
    assert email == "amit@example.com" and stored.token_hash == hash_opaque_token(token)
    assert expires_at.tzinfo is not None


def test_reset_request_sends_nothing_for_unknown_accounts(db, monkeypatch):
    sent = []
    monkeypatch.setattr(auth, "send_password_reset_email", lambda *a: sent.append(a) or "logged")
    auth.password_reset_request(payload=PasswordResetRequest(email="nobody@example.com"), request=make_request(), db=db)
    assert sent == []


def test_reset_email_links_to_the_reset_page_with_the_token():
    from app.core.mail import OutgoingEmail
    from app.services import password_reset

    captured: list[OutgoingEmail] = []

    class Sender:
        def send(self, email):
            captured.append(email)
            return "sent"

    status = password_reset.send_password_reset_email("amit@example.com", "tok123", utcnow() + timedelta(minutes=30), sender=Sender())
    assert status == "sent"
    assert "#reset-password?token=tok123" in captured[0].text_body and captured[0].to == "amit@example.com"
