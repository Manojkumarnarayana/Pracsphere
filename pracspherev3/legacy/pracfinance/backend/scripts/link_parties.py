"""Match PracFinance customers to PracHub parties (PLATFORM-CONTRACTS.md, contract 1). One-time and repeatable.

    cd backend; .venv\\Scripts\\python -m scripts.link_parties            report only: what would be linked, what has no party
    cd backend; .venv\\Scripts\\python -m scripts.link_parties --apply    link the matches (each one audited and sent to PracHub)
    options: --legal-entity <id> (one company; default: PRACFINANCE_PLATFORM_LEGAL_ENTITY_IDS, else every company)

Match order per customer: the exact GSTIN in PracHub, else the PAN (the PAN field, else the PAN inside the GSTIN). Customers with neither are
skipped. Uses HUB_URL and HUB_SERVICE_KEY. Never creates parties in PracHub, never changes a customer that is already linked and never sets
portal_visible (a person shares a customer in the portal).
"""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.billing.models import Customer
from app.platform.hub import client as hub
from app.platform.hub import events as hub_events
from app.platform.hub import scoped_entity_ids


async def run(session: AsyncSession, apply: bool = False, legal_entity_id: str | None = None) -> dict[str, list]:
    out: dict[str, list] = {"linked": [], "would_link": [], "no_party": [], "merged": [], "no_identifier": []}
    stmt = select(Customer).where(Customer.party_id.is_(None)).order_by(Customer.name)
    ids = {legal_entity_id} if legal_entity_id else scoped_entity_ids()
    if ids:
        stmt = stmt.where(Customer.legal_entity_id.in_(ids))
    for c in list((await session.scalars(stmt)).all()):
        if not (c.gstin or c.pan):
            out["no_identifier"].append((c.id, c.name))
            continue
        p, on = await hub.lookup_customer(c.gstin, c.pan)  # HubUnavailable propagates: a partial run is fine, run again later
        if p is None:
            out["no_party"].append((c.id, c.name, c.gstin or c.pan))
            continue
        if p.get("status") == "merged":
            out["merged"].append((c.id, c.name, c.gstin or c.pan, p.get("merged_into_id")))
            continue
        snap = hub.snapshot(p)
        if not apply:
            out["would_link"].append((c.id, c.name, c.gstin or c.pan, snap["party_id"], on))
            continue
        hub_events.link_customer(session, c, snap, matched_on=on, actor=None)
        await session.commit()
        out["linked"].append((c.id, c.name, c.gstin or c.pan, c.party_id, on))
    return out


async def _main(argv: list[str]) -> int:  # pragma: no cover
    from app.db.session import SessionLocal

    le = argv[argv.index("--legal-entity") + 1] if "--legal-entity" in argv else None
    async with SessionLocal() as session:
        try:
            res = await run(session, apply="--apply" in argv, legal_entity_id=le)
        except hub.HubUnavailable as e:
            print(f"PracHub unreachable or not configured ({e}); nothing more was changed. Check HUB_URL / HUB_SERVICE_KEY and run again.")
            return 2
    for key, title in (("linked", "Linked"), ("would_link", "Would link (run with --apply)"),
                       ("no_party", "No PracHub party with this GSTIN or PAN (create it in PracHub first)"),
                       ("merged", "Identifier belongs to a merged party (report to the PracHub admin)"),
                       ("no_identifier", "No GSTIN or PAN on the customer (link by hand)")):
        rows = res[key]
        print(f"\n{title}: {len(rows)}")
        for r in rows:
            print("  ", " | ".join(str(x) for x in r))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(asyncio.run(_main(sys.argv[1:])))
