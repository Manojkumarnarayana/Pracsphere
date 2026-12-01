"""One-off admin backfill: recompute the due date of OPEN invoices whose due date is their invoice date (Feature Upgrade 1, Part 08).

    python -m scripts.backfill_invoice_due_dates --entity <legal_entity_id> --dry-run
    python -m scripts.backfill_invoice_due_dates --entity <legal_entity_id> --apply --actor-subject <X-User-Subject of the person running it>

Run from ``backend/``. ``--database-url`` takes the ``postgresql+asyncpg://`` form; without it the application's setting is used (``localhost`` is
rewritten to ``127.0.0.1``, see CLAUDE.md).

Why: NIVAH's loader wrote every invoice with ``due_date = invoice_date``, so every open invoice is overdue from the day it was issued and ageing is
meaningless. The candidates are the company's invoices that are open (``posted`` or ``partially_paid``) and whose due date equals the invoice date;
each gets ``invoice_date + effective terms``, where the effective terms are the customer's ``credit_terms_days``, or, when the customer has none
(NULL, migration 148), the company default ``billing_settings.default_due_days`` (30 when there are no billing settings). A candidate whose terms
are 0 days (due on receipt) is listed and left as it is.

``--dry-run`` runs inside a READ ONLY transaction and changes nothing. ``--apply`` updates ``invoices.due_date`` of the changed invoices and writes
one audit event ``billing.invoice.due_date_backfill`` (every invoice with its old and new due date) in one transaction. Only the due date changes:
journals (posted journals are immutable), amounts, statuses and receipts are not touched. Re-running finds nothing more to change.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.accounting.models import LegalEntity
from app.modules.billing import credit_terms_service as service
from app.modules.billing.credit_terms_service import OPEN, Report, plan  # noqa: F401  (re-exported: the plan lives in the service since FU2-09)

# Feature Upgrade 2, Part 09 (B14): the plan and the update moved to modules/billing/credit_terms_service.py, which the PracBilling credit-terms
# screen calls too; this script keeps its arguments, behaviour and output.
apply = service.apply_backfill


async def run(session: AsyncSession, entity_id: str, *, do_apply: bool, actor_user_id: str | None = None) -> Report:
    """One transaction. A dry run is READ ONLY and rolled back; an apply commits the due dates and the audit event together."""
    if await session.get(LegalEntity, entity_id) is None:
        raise SystemExit(f"No legal entity {entity_id}")
    await session.rollback()  # the service's dry run starts its own transaction with SET TRANSACTION READ ONLY
    return await service.run(session, entity_id, do_apply=do_apply, actor_user_id=actor_user_id)


def render(report: Report, limit: int = 60) -> str:
    out = [f"Invoice due-date backfill - {report.entity_name} ({report.entity_id}) - {report.mode.upper()}",
           f"company default: {report.company_default_days if report.company_default_days is not None else 'none (30)'} days", ""]
    out.append(f"{'invoice':<16}{'customer':<34}{'invoice date':<14}{'due now':<12}{'terms':>6}  {'source':<16}{'new due':<12}")
    for line in report.lines[:limit]:
        out.append(f"{line.number[:15]:<16}{line.customer[:33]:<34}{line.invoice_date.isoformat():<14}{line.due_date.isoformat():<12}{line.terms_days:>6}  "
                   f"{line.terms_source:<16}{line.new_due_date.isoformat() if line.changes else '(unchanged)':<12}")
    if len(report.lines) > limit:
        out.append(f"... {len(report.lines) - limit} more")
    out.append("")
    out.append(json.dumps(report.summary()))
    return "\n".join(out)


async def _actor(session: AsyncSession, subject: str | None, organisation_id: str) -> str | None:
    if not subject:
        return None
    from app.modules.security.models import SecurityUser

    user_id = await session.scalar(select(SecurityUser.id).where(SecurityUser.external_subject == subject, SecurityUser.organisation_id == organisation_id))
    if user_id is None:
        raise SystemExit(f"No user with subject {subject!r} in the entity's organisation")
    return user_id


async def main_async(args: argparse.Namespace) -> int:
    from app.core.config import get_settings

    url = (args.database_url or get_settings().database_url).replace("@localhost:", "@127.0.0.1:")
    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            actor = None
            if args.apply:
                entity = await session.get(LegalEntity, args.entity)
                if entity is None:
                    raise SystemExit(f"No legal entity {args.entity}")
                actor = await _actor(session, args.actor_subject, entity.organisation_id)
                await session.rollback()
            report = await run(session, args.entity, do_apply=args.apply, actor_user_id=actor)
        print(render(report, limit=args.limit))
    finally:
        await engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--entity", required=True, help="legal_entity_id")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    parser.add_argument("--actor-subject", help="X-User-Subject of the person applying (recorded on the audit event)")
    parser.add_argument("--limit", type=int, default=60, help="rows to print")
    parser.add_argument("--database-url")
    args = parser.parse_args(argv)
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
