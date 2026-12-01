"""Read only: the Tally customers list of a company (Feature Upgrade 2, Part 07, B9).

    python -m scripts.tally_customer_proposals --entity <legal_entity_id> [--json] [--database-url postgresql+asyncpg://...]

Run from ``backend/``. Prints every Sundry Debtors ledger of the local Tally database (``pam_tally_masters``) that names no PracBilling customer,
with the suggestion ``GET /api/v1/billing/tally-customers`` would make (create, link to a customer, dismiss) and the prefilled fields. Runs
inside a READ ONLY transaction, writes nothing and never calls Tally. Works on a database without migrations 142 / 154 (the Tally ledger
aliases and the dismissals are then read as empty).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.accounting.models import LegalEntity
from app.modules.billing import tally_customers_logic as logic
from app.modules.billing import tally_customers_service as svc


async def _table(session: AsyncSession, table: str) -> bool:
    return bool(await session.scalar(text("SELECT to_regclass(:t) IS NOT NULL"), {"t": f"public.{table}"}))


async def report(session: AsyncSession, entity_id: str) -> dict:
    await session.execute(text("SET TRANSACTION READ ONLY"))
    try:
        entity = await session.get(LegalEntity, entity_id)
        if entity is None:
            raise SystemExit(f"No legal entity {entity_id}")
        loaded = await svc.load(session, entity, with_aliases=await _table(session, "customer_payer_aliases"),
                                with_dismissals=await _table(session, "billing_tally_ledger_dismissals"))
        items, counts = logic.proposals(loaded.ledgers, loaded.group_parents, loaded.customers, loaded.aliases, loaded.dismissals, loaded.director_names)
        return {"entity": entity.name, "entity_id": entity.id, "counts": counts, "director_names_from_notes": sorted(loaded.director_names),
                "proposals": [svc.proposal_row(loaded, p) for p in items]}
    finally:
        await session.rollback()


def render(data: dict) -> str:
    out = [f"Tally customers - {data['entity']} ({data['entity_id']}) - DRY RUN (read only)", ""]
    out.append(f"{'Tally ledger':<32}{'group':<18}{'suggestion':<10}{'customer':<34}why")
    for p in data["proposals"]:
        s = p["suggestion"]
        customer = (s["customer"] or {}).get("name") or ", ".join(c["name"] for c in s["candidates"]) or "-"
        notes = "; ".join([s["reason"], *s["warnings"]])
        out.append(f"{p['tally_ledger'][:31]:<32}{str(p['tally_group'] or '')[:17]:<18}{s['action']:<10}{customer[:33]:<34}{notes}")
    out.append("")
    out.append(json.dumps({k: v for k, v in data.items() if k != "proposals"}, default=str))
    return "\n".join(out)


async def main_async(args: argparse.Namespace) -> int:
    from app.core.config import get_settings

    url = (args.database_url or get_settings().database_url).replace("@localhost:", "@127.0.0.1:")
    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            data = await report(session, args.entity)
        print(json.dumps(data, default=str, indent=1) if args.json else render(data))
    finally:
        await engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--entity", required=True, help="legal_entity_id")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--database-url")
    return asyncio.run(main_async(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
