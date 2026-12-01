"""Regenerate the single Alembic baseline revision (`alembic/versions/*_0001_baseline.py`) from the table modules.

PracSupport has NOT gone live yet, so there is exactly one revision, which creates every table. Until the first
deploy, tables are added by regenerating it (not by stacking revisions). After the first deploy to the real database
NEVER regenerate: add normal revisions with `alembic revision --autogenerate -m "..."`.

Usage (from PracSupport/backend; needs an EMPTY, disposable PostgreSQL database; never the live one):

    python tools/regen_alembic_baseline.py --url postgresql+asyncpg://postgres@127.0.0.1:5434/pracsupport_alembic_scratch

The script refuses a database that already has tables. It deletes the old baseline, autogenerates a new one against the
empty database, then runs `upgrade head`, `check` (no drift) and `downgrade base` to prove it. The database server needs
`max_locks_per_transaction = 1024` (one migration transaction creates ~1,600 tables).
"""
from __future__ import annotations

import argparse
import asyncio
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

BACKEND = Path(__file__).resolve().parent.parent
VERSIONS = BACKEND / "alembic" / "versions"


async def _table_count(url: str) -> int:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            return (await conn.execute(text("select count(*) from pg_tables where schemaname = 'public' and tablename <> 'alembic_version'"))).scalar_one()
    finally:
        await engine.dispose()


def _alembic(url: str, *args: str) -> None:
    cmd = [sys.executable, "-m", "alembic", "-x", f"url={url}", *args]
    print("+", " ".join(cmd[3:]))
    subprocess.run(cmd, cwd=BACKEND, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="SQLAlchemy asyncpg URL of an EMPTY scratch database")
    args = ap.parse_args()

    if asyncio.run(_table_count(args.url)):
        print("Refusing: the database is not empty. Use a fresh scratch database.", file=sys.stderr)
        return 2

    for old in VERSIONS.glob("*.py"):
        old.unlink()
    _alembic(args.url, "revision", "--autogenerate", "--rev-id", "0001", "-m", "baseline")
    _alembic(args.url, "upgrade", "head")
    _alembic(args.url, "check")
    _alembic(args.url, "downgrade", "base")
    print("Baseline regenerated and verified (upgrade, no drift, downgrade).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
