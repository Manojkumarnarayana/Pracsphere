from decimal import Decimal

import pytest
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.schemas.finance import JournalLineRead
import run as backend_run


def test_database_url_maps_sslmode_without_changing_password() -> None:
    settings = Settings(
        database_url=(
            "postgresql+asyncpg://user:p%40ss-sslmode%3Dsecret@db.example/pracsync"
            "?application_name=pracsync&sslmode=verify-full"
        )
    )

    url = make_url(settings.database_url)
    assert url.password == "p@ss-sslmode=secret"
    assert url.query["application_name"] == "pracsync"
    assert url.query["ssl"] == "verify-full"
    assert "sslmode" not in url.query


def test_database_url_maps_disabled_ssl() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://user:password@localhost/db?sslmode=disable"
    )

    assert make_url(settings.database_url).query["ssl"] == "disable"


def test_database_url_unsupported_sslmode_raises() -> None:
    with pytest.raises(ValueError):
        Settings(
            database_url=(
                "postgresql+asyncpg://user:password@db.example/pracsync"
                "?sslmode=bogus"
            )
        )


def test_journal_line_read_does_not_apply_create_invariant() -> None:
    line = JournalLineRead(
        id="persisted-line",
        line_number=1,
        ledger="Suspense",
        debit=Decimal("0"),
        credit=Decimal("0"),
    )

    assert line.debit == line.credit == Decimal("0")


def test_shared_database_fallback_respects_pracsync_env_file(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    def env_values(path):
        if path == backend_run.Path(backend_run.__file__).resolve().parent / ".env":
            return {"DATABASE_URL": "postgresql+asyncpg://own/pracsync"}
        return {"DB_URL": "postgresql://shared/pracsphere"}

    monkeypatch.setattr(backend_run, "dotenv_values", env_values)
    backend_run.configure_shared_services()

    assert backend_run.os.environ["DATABASE_URL"] == (
        "postgresql+asyncpg://own/pracsync"
    )
