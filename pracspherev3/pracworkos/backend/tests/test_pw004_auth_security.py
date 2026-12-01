from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.core.config import PlatformSettings
from app.core.problem_details import AppError
from app.modules.identity_access.auth_service import validate_new_password
from app.modules.identity_access.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_password_hash_round_trip() -> None:
    password = "StrongPassword123"
    encoded = hash_password(password)

    assert encoded != password
    assert verify_password(password, encoded)
    assert not verify_password("WrongPassword123", encoded)


def test_refresh_token_is_random_and_hashable() -> None:
    first = generate_refresh_token()
    second = generate_refresh_token()

    assert first != second
    assert len(first) > 40
    assert len(hash_refresh_token(first)) == 64
    assert hash_refresh_token(first) != hash_refresh_token(second)


def test_access_token_round_trip() -> None:
    settings = PlatformSettings(
        pracworkos_auth_jwt_secret="pw004-test-secret-that-is-not-default",
        pracworkos_auth_jwt_issuer="pracworkos-test",
        pracworkos_auth_jwt_audience="pracworkos-test-clients",
    )
    user_id = uuid4()
    session_id = uuid4()
    now = datetime.now(UTC)

    token, expires_at = create_access_token(
        user_id=user_id,
        session_id=session_id,
        settings=settings,
        now=now,
    )

    claims = decode_access_token(token, settings)

    assert claims.user_id == user_id
    assert claims.session_id == session_id
    assert claims.expires_at == expires_at


def test_production_rejects_default_jwt_secret() -> None:
    settings = PlatformSettings(
        pracworkos_env="production",
        pracworkos_auth_jwt_secret="change-me-development-only",
    )

    with pytest.raises(RuntimeError):
        settings.validate_auth_security()


def test_password_policy_rejects_weak_password() -> None:
    settings = PlatformSettings(
        pracworkos_auth_password_min_length=12,
    )

    with pytest.raises(AppError):
        validate_new_password("alllowercase1", settings)


def test_password_policy_accepts_reasonable_password() -> None:
    settings = PlatformSettings(
        pracworkos_auth_password_min_length=12,
    )

    validate_new_password("StrongPassword123", settings)
