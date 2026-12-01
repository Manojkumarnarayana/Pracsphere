"""Test database: a scratch PostgreSQL (default 127.0.0.1:5434, database pracsphere_leads_test).

Create it once:  psql -h 127.0.0.1 -p 5434 -U postgres -c "CREATE DATABASE pracsphere_leads_test"
Override with TEST_DATABASE_URL. If the server is unreachable every DB test is SKIPPED (nothing is started for you).
The schema is built by running the real Alembic migration (`alembic upgrade head`) and the leads table is emptied
before each test. Never point TEST_DATABASE_URL at a real database: the schema is dropped to downgrade/upgrade.
"""

import asyncio
import os
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://postgres@127.0.0.1:5434/pracsphere_leads_test"
)
BACKEND_DIR = Path(__file__).resolve().parent.parent
os.environ["DATABASE_URL"] = TEST_DATABASE_URL  # app.config / alembic read this
# A throwaway key per test run (never a real key): app.main refuses to start without one.
from cryptography.fernet import Fernet  # noqa: E402

os.environ["LEADS_PII_KEYS"] = Fernet.generate_key().decode()
PII_FIELDS = ("name", "email", "phone", "company", "message")


def _server_up() -> bool:
    u = urlparse(TEST_DATABASE_URL.replace("+asyncpg", ""))
    try:
        with socket.create_connection((u.hostname or "127.0.0.1", u.port or 5432), timeout=2):
            return True
    except OSError:
        return False


@pytest.fixture(scope="session")
def db_ready():
    if not _server_up():
        pytest.skip(f"scratch PostgreSQL not reachable ({TEST_DATABASE_URL}); DB tests skipped")
    for args in (["downgrade", "base"], ["upgrade", "head"]):
        r = subprocess.run(
            [sys.executable, "-m", "alembic", *args], cwd=BACKEND_DIR, capture_output=True, text=True, timeout=120
        )
        assert r.returncode == 0, r.stderr
    return True


@pytest.fixture
def sessions(db_ready):
    """Session factory on a fresh engine without pooling (TestClient runs each request on its own event loop)."""
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)

    async def truncate():
        async with engine.begin() as conn:
            await conn.execute(text("TRUNCATE leads"))

    asyncio.run(truncate())
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


@pytest.fixture(autouse=True)
def _fresh_rate_limit():
    from app.ratelimit import limiter

    limiter.reset()
    yield
    limiter.reset()


def raw_rows(sessions, sql="SELECT * FROM leads ORDER BY received_at"):
    """Rows exactly as stored (PII columns hold Fernet tokens)."""

    async def run():
        async with sessions() as s:
            return [dict(r) for r in (await s.execute(text(sql))).mappings().all()]

    return asyncio.run(run())


def fetch_rows(sessions, sql="SELECT * FROM leads ORDER BY received_at"):
    """Rows with the PII columns decrypted (what the application sees)."""
    from app import crypto

    rows = raw_rows(sessions, sql)
    for row in rows:
        for field in PII_FIELDS:
            if field in row:
                row[field] = crypto.decrypt(row[field])
    return rows


def run_async(coro):
    return asyncio.run(coro)
