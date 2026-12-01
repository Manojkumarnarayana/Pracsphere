"""prod1 PR-01 (E2E audit 1, D-J10-01): the PracAuth tenant pin is required outside APP_ENV=local|test, and when it is
set a token of any other PracAuth tenant is refused."""
from __future__ import annotations

import pytest

from app import auth
from app.config import Settings, get_settings


def test_production_refuses_to_start_without_tenant_id():
    with pytest.raises(ValueError, match="PRACAUTH_TENANT_ID must be set"):
        Settings(_env_file=None, app_env="production", pracauth_tenant_id="")


def test_unset_app_env_means_production(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    with pytest.raises(ValueError, match="PRACAUTH_TENANT_ID must be set"):
        Settings(_env_file=None, pracauth_tenant_id=" ")


def test_production_starts_with_tenant_id():
    assert Settings(_env_file=None, app_env="production", pracauth_tenant_id="tenant-a").pracauth_tenant_id == "tenant-a"


@pytest.mark.parametrize("env", ["local", "test", "LOCAL"])
def test_local_and_test_may_leave_it_empty(env):
    assert Settings(_env_file=None, app_env=env, pracauth_tenant_id="").app_env == env


def test_token_of_another_tenant_is_refused(http, login, fake_auth, monkeypatch):
    pinned = get_settings().model_copy(update={"pracauth_tenant_id": "some-other-tenant"})
    monkeypatch.setattr(auth, "get_settings", lambda: pinned)
    assert http.get("/api/auth/me", headers=login("admin")).status_code == 401


def test_token_of_the_pinned_tenant_is_accepted(http, login, fake_auth, monkeypatch):
    pinned = get_settings().model_copy(update={"pracauth_tenant_id": fake_auth.tenant_id})
    monkeypatch.setattr(auth, "get_settings", lambda: pinned)
    assert http.get("/api/auth/me", headers=login("admin")).status_code == 200
