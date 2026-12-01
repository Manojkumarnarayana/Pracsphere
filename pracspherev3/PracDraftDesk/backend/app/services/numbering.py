"""Draft numbers DD/<FY>/<seq>, per tenant, FY April-March in Asia/Kolkata (spec 03 lifecycle notes)."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import NumberingSequence

IST = ZoneInfo("Asia/Kolkata")


def financial_year(now: datetime | None = None) -> str:
    d = (now or datetime.now(IST)).astimezone(IST)
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{str(start + 1)[-2:]}"


def next_draft_no(db: Session, tenant_id: str, prefix: str, now: datetime | None = None) -> str:
    fy = financial_year(now)
    q = select(NumberingSequence).where(NumberingSequence.tenant_id == tenant_id, NumberingSequence.prefix == prefix,
                                        NumberingSequence.financial_year == fy)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        q = q.with_for_update()
    seq = db.scalar(q)
    if seq is None:
        seq = NumberingSequence(tenant_id=tenant_id, prefix=prefix, financial_year=fy, next_value=1)
        db.add(seq)
        db.flush()
    n = seq.next_value
    seq.next_value = n + 1
    return f"{prefix}/{fy}/{n:05d}"
