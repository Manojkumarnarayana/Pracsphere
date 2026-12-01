from __future__ import annotations

from pathlib import Path

import pytest

from app.modules.database_platform.backup import (
    parse_postgresql_url,
)
from app.modules.database_platform.connection_policy import (
    DatabasePoolPolicy,
)
from app.modules.database_platform.migration_safety import (
    scan_migration,
)
from app.modules.database_platform.retention import (
    retention_policy_registry,
)


def test_database_pool_policy_defaults(
    monkeypatch,
) -> None:
    for name in [
        "DB_POOL_SIZE",
        "DB_MAX_OVERFLOW",
        "DB_POOL_TIMEOUT_SECONDS",
        "DB_POOL_RECYCLE_SECONDS",
        "DB_STATEMENT_TIMEOUT_MS",
        "DB_LOCK_TIMEOUT_MS",
        "DB_IDLE_TRANSACTION_TIMEOUT_MS",
        "DB_APPLICATION_NAME",
    ]:
        monkeypatch.delenv(
            name,
            raising=False,
        )

    policy = DatabasePoolPolicy.from_env()

    assert policy.pool_size == 10
    assert policy.max_overflow == 20
    assert policy.statement_timeout_ms == 60000

    options = policy.sqlalchemy_engine_options()

    assert options["pool_pre_ping"] is True
    assert (
        options["connect_args"]["server_settings"][
            "timezone"
        ]
        == "UTC"
    )


def test_database_pool_policy_rejects_invalid_env(
    monkeypatch,
) -> None:
    monkeypatch.setenv(
        "DB_POOL_SIZE",
        "0",
    )

    with pytest.raises(ValueError):
        DatabasePoolPolicy.from_env()


def test_postgresql_url_parse_does_not_require_password() -> None:
    info = parse_postgresql_url(
        "postgresql+asyncpg://app@localhost:5432/pracworkos?sslmode=require"
    )

    assert info.host == "localhost"
    assert info.port == 5432
    assert info.database == "pracworkos"
    assert info.user == "app"
    assert info.password is None
    assert info.sslmode == "require"


def test_postgresql_url_parse_decodes_password() -> None:
    info = parse_postgresql_url(
        "postgresql://app:p%40ss@db.example:5432/pracworkos"
    )

    assert info.password == "p@ss"


def test_builtin_retention_policy_registered() -> None:
    policy = retention_policy_registry.get(
        "api.idempotency.expired"
    )

    assert policy is not None
    assert policy.enabled_by_default is True


def test_migration_safety_blocks_upgrade_drop_table(
    tmp_path: Path,
) -> None:
    path = tmp_path / "001_bad.py"
    path.write_text(
        """
def upgrade():
    op.drop_table("important")

def downgrade():
    pass
""",
        encoding="utf-8",
    )

    findings = scan_migration(
        path
    )

    assert any(
        item.severity == "ERROR"
        and item.code == "DROP_TABLE"
        for item in findings
    )


def test_migration_safety_ignores_downgrade_drop_table(
    tmp_path: Path,
) -> None:
    path = tmp_path / "001_good.py"
    path.write_text(
        """
def upgrade():
    op.create_table("new_table")

def downgrade():
    op.drop_table("new_table")
""",
        encoding="utf-8",
    )

    findings = scan_migration(
        path
    )

    assert not any(
        item.code.startswith("DROP_TABLE")
        for item in findings
    )


def test_destructive_marker_downgrades_to_warning(
    tmp_path: Path,
) -> None:
    path = tmp_path / "001_reviewed.py"
    path.write_text(
        """
def upgrade():
    # migration-safety: allow-destructive
    op.drop_column("example", "old_column")

def downgrade():
    pass
""",
        encoding="utf-8",
    )

    findings = scan_migration(
        path
    )

    assert any(
        item.severity == "WARNING"
        and item.code == "DROP_COLUMN"
        for item in findings
    )
