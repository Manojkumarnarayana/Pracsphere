"""prod1 PR-01 (E2E audit 1, D-J10-01): with AUTH_MODE=pracauth the PracAuth tenant pin is required outside
ENVIRONMENT=local|test; without it a grant held in any PracAuth tenant would be accepted."""
from __future__ import annotations

import pytest

from app.core import config as core_config
from app.main import lifespan
from app.modules.identity import pracauth


@pytest.fixture()
def env(monkeypatch):
    def _set(environment: str, tenant_id: str) -> None:
        monkeypatch.setenv("AUTH_MODE", "pracauth")
        monkeypatch.setenv("PRACAUTH_URL", "http://pracauth.test")
        monkeypatch.setenv("PRACAUTH_TENANT_ID", tenant_id)
        monkeypatch.setenv("ENVIRONMENT", environment)
        pracauth.get_settings.cache_clear()
        core_config.get_settings.cache_clear()
    yield _set
    pracauth.get_settings.cache_clear()
    core_config.get_settings.cache_clear()


@pytest.mark.asyncio
@pytest.mark.parametrize("environment", ["production", "development"])
async def test_pracauth_without_tenant_id_refuses_to_start(env, environment):
    env(environment, "")
    with pytest.raises(RuntimeError, match="PRACAUTH_TENANT_ID must be set"):
        async with lifespan(None):
            pass
