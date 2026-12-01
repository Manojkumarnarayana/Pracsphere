"""PracFEMA retention classes (PLATFORM-CONTRACTS.md contract 13, gap1 P1-09). Periods are cited and UNVERIFIED.

    python -m app.services.retention            # dry run: what is past retention, what is held
    python -m app.services.retention --apply    # delete (needs GOVERNANCE_PURGE_ENABLED=true and PracHub holds)

No record-keeping period for an adviser's FEMA file was found in FEMA 1999 or the RBI master directions. Firm policy:
8 years after the filing (or the transaction), aligned to the Companies Act 2013 s.128(5) books horizon (8 financial
years). Unverified until a professional signs it off (spec/09). Audit logs are never purged here.
"""
from __future__ import annotations

import sys
from datetime import date

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, object_session

from ..models import FemaFiling, FemaTransaction, WorkItem
from .governance_engine import RetentionClass, cli

EIGHT_YEARS = 8 * 365 + 2
FIRM_POLICY = ("Firm policy, 8 years (no adviser period in FEMA 1999 / RBI master directions found; aligned to Companies "
               "Act 2013 s.128(5)); unverified")


def _d(v) -> date | None:  # noqa: ANN001
    return v.date() if hasattr(v, "date") and callable(v.date) else v


def filing_basis(f: FemaFiling) -> date | None:
    """Only filed returns age out; an unfiled one is live work."""
    if not f.filed_on:
        return None
    return max(x for x in (f.filed_on, f.acknowledged_on) if x)


def txn_basis(t: FemaTransaction) -> date | None:
    """A transaction ages from its date or the last filing about it, never while a filing about it is unfiled."""
    db = object_session(t)
    filings = db.scalars(select(FemaFiling).where(FemaFiling.transaction_id == t.id)).all() if db else []
    if any(f.filed_on is None for f in filings):
        return None
    dates = [t.txn_date, t.allotted_on, t.refunded_on] + [filing_basis(f) for f in filings]
    return max(d for d in dates if d)


def _delete_txn(db: Session, t: FemaTransaction) -> None:
    # filings keep their own retention (and any hold on them); they only lose the link
    db.execute(update(FemaFiling).where(FemaFiling.transaction_id == t.id).values(transaction_id=None))
    db.delete(t)


def classes() -> list[RetentionClass]:
    return [
        RetentionClass(key="fema_filings", label="FEMA filings (filed)", entity="fema_filing", model=FemaFiling,
                       record_type="fema_filing", basis=filing_basis, basis_text="filed / acknowledged date",
                       period_days=EIGHT_YEARS, period_text="8 years", source=FIRM_POLICY, party_of=lambda f: [f.party_id]),
        RetentionClass(key="fema_transactions", label="FEMA transactions", entity="fema_transaction",
                       model=FemaTransaction, record_type="fema_transaction", basis=txn_basis,
                       basis_text="transaction date or the last filing about it (all filings filed)",
                       period_days=EIGHT_YEARS, period_text="8 years", source=FIRM_POLICY,
                       party_of=lambda t: [t.party_id], delete=_delete_txn),
        RetentionClass(key="work_items_finished", label="Finished work checklists", entity="work_item", model=WorkItem,
                       record_type="work_item",
                       basis=lambda w: (w.completed_on or _d(w.updated_at)) if w.status in ("done", "cancelled") else None,
                       basis_text="done or cancelled (completed date)", period_days=EIGHT_YEARS, period_text="8 years",
                       source=FIRM_POLICY, party_of=lambda w: [w.party_id],
                       query=lambda t: select(WorkItem).where(WorkItem.tenant_id == t,
                                                              or_(WorkItem.status == "done", WorkItem.status == "cancelled"))),
    ]


if __name__ == "__main__":  # pragma: no cover
    sys.exit(cli(classes))
