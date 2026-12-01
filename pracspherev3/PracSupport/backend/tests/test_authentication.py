"""Local sign-in service tests on PostgreSQL (users, auth_login_attempts, auth_sessions).

Each test works with its own e-mail address, so the shared test database needs no cleanup between tests."""

from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.security import hash_password
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.identity import auth_login_attempts, auth_sessions, users
from app.modules.identity.authentication import service
from app.modules.identity.schema import LoginRequest
from tests.conftest import identity_pg_unit


PASSWORD = "Correct-Horse-Battery-42"
PASSWORD_HASH = hash_password(PASSWORD)


@pytest.fixture(autouse=True)
def _tables(pgdb):
    """The session `pgdb` fixture creates the PostgreSQL tables."""


@pytest.fixture
def email():
    return f"agent-{uuid4().hex[:10]}@example.com"


async def add_user(email: str, **overrides):
    user = {
        "email": email,
        "email_normalized": email,
        "display_name": "Agent Example",
        "persona": "agent",
        "active": True,
        "password_hash": PASSWORD_HASH,
        "role_keys": [],
        "group_ids": [],
    }
    user.update(overrides)
    return await q.insert(await current_pg(), users, user)


async def attempts(email: str):
    return await q.find(await current_pg(), auth_login_attempts, auth_login_attempts.c.email == email)


def login_payload(email: str, **overrides):
    values = {
        "email": email,
        "password": PASSWORD,
    }
    values.update(overrides)
    return LoginRequest(**values)


async def test_login_derives_persona_from_account(email):
    async with identity_pg_unit():
        user = await add_user(email)

        result = await service.login(login_payload(email))

        assert result["access_token"]
        assert result["refresh_token"]
        assert result["user"].persona == "agent"
        sessions = await q.find(await current_pg(), auth_sessions, auth_sessions.c.user_id == user["_id"])
        assert len(sessions) == 1
        assert sessions[0]["persona"] == "agent"


async def test_login_normalizes_email_case(email):
    async with identity_pg_unit():
        await add_user(email)

        result = await service.login(
            login_payload(email.upper()),
        )

        assert result["user"].email == email


async def test_login_ignores_stale_persona_field(email):
    async with identity_pg_unit():
        await add_user(email)

        payload = LoginRequest.model_validate(
            {
                "email": email,
                "password": PASSWORD,
                "persona": "admin",
            }
        )

        assert "persona" not in payload.model_dump()

        result = await service.login(payload)

        assert result["user"].persona == "agent"


async def test_login_wrong_password_returns_generic_401(email):
    async with identity_pg_unit():
        await add_user(email)

        with pytest.raises(HTTPException) as excinfo:
            await service.login(login_payload(email, password="wrong-password"))

        assert excinfo.value.status_code == 401
        assert excinfo.value.detail == "Invalid email or password"
        assert (await attempts(email))[0]["failures"] == 1


async def test_login_unknown_email_returns_same_generic_401(email):
    async with identity_pg_unit():
        with pytest.raises(HTTPException) as excinfo:
            await service.login(
                login_payload(email),
            )

        assert excinfo.value.status_code == 401
        assert excinfo.value.detail == "Invalid email or password"


async def test_login_inactive_user_rejected_with_generic_401(email):
    async with identity_pg_unit():
        await add_user(email, active=False)

        with pytest.raises(HTTPException) as excinfo:
            await service.login(login_payload(email))

        assert excinfo.value.status_code == 401
        assert excinfo.value.detail == "Invalid email or password"


async def test_login_locks_out_after_max_failures(email):
    async with identity_pg_unit():
        await add_user(email)

        for _ in range(service.MAX_FAILED_LOGIN_ATTEMPTS):
            with pytest.raises(HTTPException) as excinfo:
                await service.login(
                    login_payload(email, password="wrong-password"),
                )
            assert excinfo.value.status_code == 401

        # Even the correct password is refused while locked out.
        with pytest.raises(HTTPException) as excinfo:
            await service.login(login_payload(email))

        assert excinfo.value.status_code == 429


async def test_successful_login_clears_failed_attempts(email):
    async with identity_pg_unit():
        await add_user(email)

        for _ in range(2):
            with pytest.raises(HTTPException):
                await service.login(
                    login_payload(email, password="wrong-password"),
                )

        assert (await attempts(email))[0]["failures"] == 2

        await service.login(login_payload(email))

        assert await attempts(email) == []


async def test_expired_failed_attempts_are_ignored(email):
    """PostgreSQL ignores (and then deletes) expired rows."""

    from datetime import UTC, datetime, timedelta

    async with identity_pg_unit():
        await add_user(email)
        await q.insert(
            await current_pg(),
            auth_login_attempts,
            {
                "email": email,
                "failures": service.MAX_FAILED_LOGIN_ATTEMPTS,
                "expires_at": datetime.now(UTC) - timedelta(minutes=1),
            },
        )

        result = await service.login(login_payload(email))

        assert result["access_token"]
        assert await attempts(email) == []
