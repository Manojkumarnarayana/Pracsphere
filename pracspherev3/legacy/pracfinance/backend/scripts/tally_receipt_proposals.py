"""Read only: what the Tally receipt scan would propose for a company (Feature Upgrade 1, Part 08).

    python -m scripts.tally_receipt_proposals --entity <legal_entity_id>
    python -m scripts.tally_receipt_proposals --entity <id> --assume-director 2301 --assume-link "IDFC CA -7899=2301:2026-04-01:2027-03-31"

Run from ``backend/``. ``--database-url`` takes the ``postgresql+asyncpg://`` form; without it the application's setting is used (``localhost`` is
rewritten to ``127.0.0.1``, see CLAUDE.md).

Reads the Receipt vouchers of the local database (``pam_tally_source_vouchers``) and prints, per voucher, the proposal the scan
(``POST /api/v1/billing/tally-receipts/scan``) would make: money ledger -> settlement account and treatment, party ledger -> customer, payment
mode, reference and issues. Runs inside a READ ONLY transaction and writes nothing; it never calls Tally. It works on a database without
migrations 143 / 147 (the registered settlement accounts and the ledger links are then read as empty).

``--assume-director CODE`` treats that account as a registered director's account and ``--assume-link "LEDGER=CODE[:FROM[:TO]]"`` as a ledger link,
for this run only (what-if: nothing is stored).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from datetime import date
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.accounting.models import Account, LegalEntity
from app.modules.billing import tally_receipts_service as svc
from app.modules.billing.models import BillingTallyLedgerLink


async def _table(session: AsyncSession, table: str) -> bool:
    return bool(await session.scalar(text("SELECT to_regclass(:t) IS NOT NULL"), {"t": f"public.{table}"}))


async def _account(session: AsyncSession, entity_id: str, code: str) -> Account:
    account = await session.scalar(select(Account).where(Account.legal_entity_id == entity_id, Account.code == code))
    if account is None:
        raise SystemExit(f"No account {code} in the company")
    return account


async def report(session: AsyncSession, entity_id: str, *, date_from: date | None, date_to: date | None, directors: list[str], links: list[str]) -> dict:
    await session.execute(text("SET TRANSACTION READ ONLY"))
    try:
        entity = await session.get(LegalEntity, entity_id)
        if entity is None:
            raise SystemExit(f"No legal entity {entity_id}")
        ctx = await svc.load_context(session, entity, with_registry=await _table(session, "billing_settlement_accounts"),
                                     with_links=await _table(session, "billing_tally_ledger_links"),
                                     with_aliases=await _table(session, "customer_payer_aliases"))
        for code in directors:
            ctx.registered[(await _account(session, entity.id, code)).id] = "director"
        for spec in links:
            ledger, _, rest = spec.partition("=")
            code, *window = rest.split(":")
            account = await _account(session, entity.id, code.strip())
            ctx.links.append(BillingTallyLedgerLink(tally_ledger=ledger.strip(), account_id=account.id, active=True,
                                                    date_from=date.fromisoformat(window[0]) if len(window) > 0 and window[0] else None,
                                                    date_to=date.fromisoformat(window[1]) if len(window) > 1 and window[1] else None))
        plans, skipped = [], []
        for voucher in await svc.receipt_vouchers(session, entity, date_from=date_from, date_to=date_to):
            if voucher.cancelled or not voucher.present:
                skipped.append(voucher.voucher_number)
                continue
            plans.append((await svc.plan_voucher(session, ctx, voucher)).as_dict(ctx))
        return {"entity": entity.name, "entity_id": entity.id, "vouchers": len(plans) + len(skipped), "skipped_cancelled_or_gone": skipped,
                "total": format(sum((Decimal(p["amount"]) for p in plans), Decimal("0")), "f"),
                "by_treatment": dict(Counter(p["treatment"] for p in plans)), "with_customer": sum(1 for p in plans if p["customer"]),
                "issues": dict(Counter(code for p in plans for code in p["issues"])), "proposals": plans}
    finally:
        await session.rollback()


def render(data: dict) -> str:
    out = [f"Tally receipt proposals - {data['entity']} ({data['entity_id']}) - DRY RUN (read only)", ""]
    out.append(f"{'no':<5}{'date':<12}{'amount':>12}  {'money ledger -> account':<40}{'treatment':<10}{'party -> customer':<38}{'mode':<14}issues")
    for p in data["proposals"]:
        money = f"{p['money_ledger']} -> {p['settlement_account'] or '-'}"
        party = f"{p['party_ledger']} -> {p['customer'] or '-'}"
        out.append(f"{str(p['voucher_number'] or ''):<5}{str(p['voucher_date'] or ''):<12}{p['amount']:>12}  {money[:39]:<40}{p['treatment']:<10}{party[:37]:<38}{p['payment_mode']:<14}{','.join(p['issues'])}")
    out.append("")
    out.append(json.dumps({k: v for k, v in data.items() if k != "proposals"}, default=str))
    return "\n".join(out)


async def main_async(args: argparse.Namespace) -> int:
    from app.core.config import get_settings

    url = (args.database_url or get_settings().database_url).replace("@localhost:", "@127.0.0.1:")
    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            data = await report(session, args.entity, date_from=args.date_from, date_to=args.date_to, directors=args.assume_director or [], links=args.assume_link or [])
        print(json.dumps(data, default=str, indent=1) if args.json else render(data))
    finally:
        await engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--entity", required=True, help="legal_entity_id")
    parser.add_argument("--date-from", type=date.fromisoformat)
    parser.add_argument("--date-to", type=date.fromisoformat)
    parser.add_argument("--assume-director", action="append", metavar="CODE", help="treat this account code as a registered director's account (this run only)")
    parser.add_argument("--assume-link", action="append", metavar="LEDGER=CODE[:FROM[:TO]]", help="treat as a Tally ledger link (this run only)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--database-url")
    args = parser.parse_args(argv)
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
