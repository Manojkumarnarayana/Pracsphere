"""Settings: Docker sets REQUIRE_DATABASE_URL so a missing DATABASE_URL fails instead of using a SQLite file."""
import pytest

from app.config import Settings


def test_require_database_url_refuses_sqlite_fallback(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("REQUIRE_DATABASE_URL", "1")
    with pytest.raises(RuntimeError, match="DATABASE_URL is not set"):
        Settings()


def test_database_url_used_when_required(monkeypatch):
    monkeypatch.setenv("REQUIRE_DATABASE_URL", "1")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/practax")
    assert Settings().database_url == "postgresql+psycopg://u:p@db:5432/practax"


def test_sqlite_fallback_without_requirement(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REQUIRE_DATABASE_URL", raising=False)
    assert Settings().database_url.startswith("sqlite:///")
