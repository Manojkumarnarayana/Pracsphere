"""Record that a live run verified a connection (PAM-INT-03, PAM-TLY-20).

The *verified* flag of a connection is deliberately not writable through any API: it means a person ran the live suite and recorded
the result. This operator script is the only writer. It needs the connection id, the date of the live run and a one-line summary
that must also be recorded in ``apps/automate/IMPLEMENTATION_STATUS.md`` ("Live runs").

    python -m scripts.mark_connector_verified <connector id> --summary "tally_live 9 passed on 2026-10-10 (run ab12cd34)"
    python -m scripts.mark_connector_verified <connector id> --clear
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timezone

from sqlalchemy import update

from app.db.session import SessionLocal
from app.modules.connect.models import ConnectorProfile


async def run(connector_id: str, summary: str | None, clear: bool) -> int:
    async with SessionLocal() as session:
        values = {"verified_at": None, "verified_note": None} if clear else {"verified_at": datetime.now(timezone.utc), "verified_note": summary}
        result = await session.execute(update(ConnectorProfile).where(ConnectorProfile.id == connector_id).values(**values))
        await session.commit()
        if result.rowcount != 1:
            print(f"no connection with id {connector_id}", file=sys.stderr)
            return 1
    print("verified flag cleared" if clear else "verified flag recorded")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("connector_id")
    parser.add_argument("--summary", help="the live-run summary (required unless --clear)")
    parser.add_argument("--clear", action="store_true")
    args = parser.parse_args(argv)
    if not args.clear and not args.summary:
        parser.error("--summary is required to record a verification")
    return asyncio.run(run(args.connector_id, args.summary, args.clear))


if __name__ == "__main__":
    raise SystemExit(main())
