"""Walk-in GST dry-run report (Feature Upgrade 2, Part 10, B16; docs/architecture/FU2-10-WALK-IN-GST.md). Read only: one READ ONLY transaction.

1. Walk-in credits already cleared by the FU1-03 reclass path (no GST): date, amount, journal. They are listed, never touched (03A B16).
2. Walk-in candidates today: open suspense credits at or below the walk-in limit, grouped per day and per month into the consolidated B2C
   invoices they would make, with the GST split at the company's (or the given) rate: taxable + CGST + SGST = gross per invoice.
3. GSTR-1 periods already filed (a consolidated invoice is refused in a filed period).

Works on a database without the Feature Upgrade tables (142+): the suspense credits are then found with the name heuristic of
``bank.feed`` (an account named "Suspense ..." or tagged ``suspense``) and nothing counts as cleared.

    .venv\\Scripts\\python -m scripts.walkin_gst_report --entity <legal_entity_id> [--rate 5] [--max 100] [--database-url ...]
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.modules.bank import walkin_logic as walkin

CANDIDATES = """
WITH suspense AS (
  SELECT a.id FROM accounts a WHERE a.legal_entity_id = :entity AND (a.name ILIKE '%suspense%' OR CAST(a.analysis_tags_json AS text) ILIKE '%"suspense"%')
)
SELECT t.id, t.transaction_date, t.amount FROM bank_transactions t
LEFT JOIN journal_lines mj ON t.matched_source_type = 'journal_line' AND mj.id = t.matched_source_id
WHERE t.legal_entity_id = :entity AND t.amount > 0 AND t.amount <= :max
  AND EXISTS (SELECT 1 FROM journal_lines jl WHERE jl.journal_id IN (mj.journal_id, t.journal_id) AND jl.account_id IN (SELECT id FROM suspense))
  {not_cleared}
ORDER BY t.transaction_date, t.id
"""


async def _exists(session, table: str) -> bool:
    return bool(await session.scalar(text("SELECT to_regclass(:t) IS NOT NULL"), {"t": table}))


async def run(session, entity: str, rate: Decimal | None, max_line: Decimal | None, after_repair: bool = False) -> dict:
    await session.execute(text("SET TRANSACTION READ ONLY"))
    has_clears = await _exists(session, "bank_suspense_clears")
    settings = {}
    if await _exists(session, "pam_settings"):
        rows = (await session.execute(text("SELECT key, value_json FROM pam_settings WHERE scope = 'entity' AND legal_entity_id = :e AND key IN "
                                           "('walkin_gst_rate', 'walkin_bulk_max_line_amount', 'walkin_clear_mode', 'walkin_invoice_period')"), {"e": entity})).all()
        settings = {k: v for k, v in rows}
    rate = rate if rate is not None else Decimal(str(settings.get("walkin_gst_rate") or "5.00"))
    max_line = max_line if max_line is not None else Decimal(str(settings.get("walkin_bulk_max_line_amount") or "100.00"))
    legacy: list[dict] = []
    if has_clears:
        legacy = [dict(r._mapping) for r in (await session.execute(text(
            "SELECT c.clear_date, c.amount, c.status, c.journal_id, c.reversal_journal_id, t.description FROM bank_suspense_clears c "
            "JOIN bank_suspense_clear_batches b ON b.id = c.batch_id LEFT JOIN bank_transactions t ON t.id = c.bank_transaction_id "
            "WHERE c.legal_entity_id = :e AND b.clear_type = 'walkin_reclass' AND c.status IN ('posted', 'reversed') ORDER BY c.clear_date, c.id"), {"e": entity})).all()]
    sql = CANDIDATES.replace("{not_cleared}", "AND NOT EXISTS (SELECT 1 FROM bank_suspense_clears c WHERE c.bank_transaction_id = t.id AND c.status IN ('pending_approval', 'posted'))"
                             if has_clears else "")
    rows = (await session.execute(text(sql), {"entity": entity, "max": max_line})).all()
    sales = [walkin.WalkinSale(r[0], r[1], Decimal(r[2])) for r in rows]
    repaired = 0
    if after_repair:  # the small credits scripts/repair_suspense_links would link to their lump-sum journals (its dry-run plan, same transaction)
        from scripts.repair_suspense_links import plan

        report = await plan(session, entity)
        ids = [i for j in report.to_link for i in j.candidate_ids]
        seen = {s.line_id for s in sales}
        if ids:
            extra = (await session.execute(text("SELECT id, transaction_date, amount FROM bank_transactions WHERE id = ANY(:ids) AND amount > 0 AND amount <= :max"),
                                           {"ids": ids, "max": max_line})).all()
            new = [walkin.WalkinSale(r[0], r[1], Decimal(r[2])) for r in extra if r[0] not in seen]
            repaired = len(new)
            sales += new
    filed = sorted(r[0] for r in (await session.execute(text("SELECT return_period FROM gstr1_returns WHERE legal_entity_id = :e AND status = 'filed'"), {"e": entity})).all())
    out = {"rate": rate, "max_line": max_line, "after_repair": after_repair, "repaired": repaired, "has_clears": has_clears, "settings": settings, "legacy": legacy, "count": len(sales),
           "total": walkin.q2(sum((s.amount for s in sales), Decimal("0"))), "filed": filed}
    for period in ("day", "month"):
        groups = walkin.group_sales(sales, period)
        out[period] = walkin.preview(groups, rate) if sales else []
        for row in out[period]:
            row["gstr1_filed"] = walkin.gstr1_period(row["invoice_date"]) in filed
    await session.rollback()
    return out


def render(report: dict) -> str:
    lines = [f"Walk-in GST dry run (read only). Rate {report['rate']}%, line limit {report['max_line']}. Settings found: {report['settings'] or 'none'}"]
    lines.append(f"Already cleared by the FU1-03 reclass path (no GST; left untouched): {len(report['legacy'])}"
                 + ("" if report["has_clears"] else " (bank_suspense_clears not on this database: migrations 142-155 not applied)"))
    for item in report["legacy"]:
        lines.append(f"  {item['clear_date']}  {Decimal(item['amount']):>10.2f}  {item['status']:<8} journal {item['journal_id']}  {item['description'] or ''}")
    lines.append(f"Walk-in candidates: {report['count']} lines, Rs {report['total']}"
                 + (f" (including {report['repaired']} lines the FU1-03 repair would link)" if report["after_repair"] else ""))
    lines.append(f"GSTR-1 periods filed: {', '.join(report['filed']) or 'none'}")
    for period in ("day", "month"):
        rows = report[period]
        lines.append(f"Per {period}: {len(rows)} consolidated invoice(s)")
        for r in rows:
            flag = "  FILED PERIOD - refused" if r["gstr1_filed"] else ""
            lines.append(f"  {r['label']:<12} {r['line_count']:>4} lines  gross {r['gross']:>10}  taxable {r['taxable']:>10}  CGST {r['cgst']:>8}  SGST {r['sgst']:>8}  tax {r['tax']:>8}{flag}")
        if rows:
            total = {k: sum((Decimal(r[k]) for r in rows), Decimal("0")) for k in ("gross", "taxable", "cgst", "sgst", "tax")}
            lines.append(f"  {'total':<12} {sum(r['line_count'] for r in rows):>4} lines  gross {total['gross']:>10}  taxable {total['taxable']:>10}  "
                         f"CGST {total['cgst']:>8}  SGST {total['sgst']:>8}  tax {total['tax']:>8}")
    return "\n".join(lines)


async def main_async(args: argparse.Namespace) -> int:
    from app.core.config import get_settings

    url = (args.database_url or get_settings().database_url).replace("@localhost:", "@127.0.0.1:")
    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            report = await run(session, args.entity, Decimal(args.rate) if args.rate else None, Decimal(args.max) if args.max else None, args.after_repair)
        print(render(report))
    finally:
        await engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--entity", required=True, help="legal_entity_id")
    parser.add_argument("--rate", help="GST rate (default: the walkin_gst_rate setting, else 5)")
    parser.add_argument("--max", help="walk-in line limit (default: the walkin_bulk_max_line_amount setting, else 100)")
    parser.add_argument("--after-repair", action="store_true", help="also count the small credits scripts.repair_suspense_links would link (its dry run)")
    parser.add_argument("--database-url")
    return asyncio.run(main_async(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())

