"""Encrypt lead PII written before encryption (or decrypt it again before a schema downgrade).

    python -m app.encrypt_existing            # dry run: counts rows that still hold clear PII, changes nothing
    python -m app.encrypt_existing --apply    # encrypts them with the first LEADS_PII_KEYS key and fills email_hash
    python -m app.encrypt_existing --rekey --apply    # re-encrypt every token with the first key (after a rotation)
    python -m app.encrypt_existing --decrypt --apply  # back to clear text (only before `alembic downgrade 0001`)

On the live database this is a live-data step: take a backup first (docs/runbook.md). Values are never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import crypto
from app.db import dispose_engine, get_sessionmaker

FIELDS = ("name", "email", "phone", "company", "message")


def _convert(value: str | None, mode: str) -> str | None:
    if value is None:
        return None
    if mode == "encrypt":
        return value if crypto.is_token(value) else crypto.encrypt(value)
    if mode == "rekey":
        return crypto.cipher().rotate(value.encode()).decode() if crypto.is_token(value) else crypto.encrypt(value)
    return crypto.decrypt(value) if crypto.is_token(value) else value  # decrypt


async def run(sessions: async_sessionmaker[AsyncSession], mode: str = "encrypt", apply: bool = False) -> dict[str, int]:
    cols = ", ".join(FIELDS)
    result = {"rows": 0, "to_change": 0, "changed": 0}
    async with sessions() as session:
        rows = (await session.execute(text(f"SELECT id, {cols}, email_hash FROM leads"))).mappings().all()
        result["rows"] = len(rows)
        for row in rows:
            new = {f: _convert(row[f], mode) for f in FIELDS}
            clear_email = crypto.decrypt(row["email"]) if crypto.is_token(row["email"]) else row["email"]
            new_hash = crypto.email_hash(clear_email) if mode != "decrypt" else row["email_hash"]
            if all(new[f] == row[f] for f in FIELDS) and new_hash == row["email_hash"]:
                continue
            result["to_change"] += 1
            if apply:
                await session.execute(
                    text(f"UPDATE leads SET {', '.join(f'{f} = :{f}' for f in FIELDS)}, email_hash = :h WHERE id = :id"),
                    {**new, "h": new_hash, "id": row["id"]},
                )
                result["changed"] += 1
        if apply:
            await session.commit()
    return result


async def _main(args: argparse.Namespace) -> int:
    mode = "decrypt" if args.decrypt else "rekey" if args.rekey else "encrypt"
    try:
        out = await run(get_sessionmaker(), mode=mode, apply=args.apply)
    finally:
        await dispose_engine()
    print(f"{mode}: {out['rows']} row(s) read, {out['to_change']} to change, {out['changed']} changed"
          + ("" if args.apply else " (dry run; add --apply)"))
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--decrypt", action="store_true", help="turn tokens back into clear text")
    g.add_argument("--rekey", action="store_true", help="re-encrypt every value with the first key")
    sys.exit(asyncio.run(_main(p.parse_args())))


if __name__ == "__main__":
    main()
