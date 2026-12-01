"""Tamper-evident audit log: a SHA-256 hash chain over `audit_logs` (gap1 P0-08).

Every new audit row gets `seq` (1, 2, 3, ...), `prev_hash` (the previous row's `row_hash`, or 64 zeros for the first)
and `row_hash` = SHA-256 of the canonical JSON of the row's content plus `prev_hash`. The chain is assigned in a
`before_flush` hook, after locking the single `audit_chain_head` row with an UPDATE, so concurrent writers on SQLite
and PostgreSQL queue up instead of forking the chain. `audit_chain_head` keeps the last seq and hash, so deleting the
newest rows is detected as well.

    python -m app.audit_chain verify      # exit 0 = intact, 1 = broken (prints where and why)
    GET /api/audit/verify                 # admin; the "Verify chain" button on the Audit log screen

Rows that existed before the chain was added are sealed into it once, at the first start-up of this version
(`seal_existing`); tampering done before that seal cannot be detected.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import sys
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import event, func, insert, select, update
from sqlalchemy.orm import Session

from .models import AuditChainHead, AuditLog, utcnow

GENESIS = "0" * 64
HEAD_ID = 1
_order = itertools.count(1)  # creation order of AuditLog objects within the process (session.new is unordered)


def _ts(v: Optional[datetime]) -> str:
    return v.isoformat(timespec="microseconds") if v else ""


def content(row: Any) -> dict:
    """The fields the hash covers (everything except id and the hash columns)."""
    return {"seq": row.seq, "ts": _ts(row.ts), "user_id": row.user_id, "username": row.username or "", "action": row.action or "",
            "entity_type": row.entity_type or "", "entity_id": row.entity_id, "detail": row.detail or "", "ip": row.ip or ""}


def compute(row: Any, prev_hash: str) -> str:
    payload = json.dumps({**content(row), "prev_hash": prev_hash}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def mark(row: AuditLog) -> AuditLog:
    """Called by audit.log: fixes the timestamp now (it is hashed) and remembers the creation order."""
    if row.ts is None:
        row.ts = utcnow()
    row._chain_order = next(_order)  # noqa: SLF001
    return row


def _lock_head(conn) -> tuple[int, str]:
    """Lock the head row (UPDATE first = write lock on SQLite, row lock on PostgreSQL), creating it if missing."""
    t = AuditChainHead.__table__
    n = conn.execute(update(t).where(t.c.id == HEAD_ID).values(seq=t.c.seq)).rowcount
    if n == 0:
        conn.execute(insert(t).values(id=HEAD_ID, seq=0, last_hash=GENESIS))
    seq, last = conn.execute(select(t.c.seq, t.c.last_hash).where(t.c.id == HEAD_ID)).one()
    return int(seq or 0), (last or GENESIS)


@event.listens_for(Session, "before_flush")
def _chain_new_rows(session: Session, _ctx, _instances) -> None:
    rows = [o for o in session.new if isinstance(o, AuditLog) and o.row_hash is None]
    if not rows:
        return
    rows.sort(key=lambda r: getattr(r, "_chain_order", 0))
    conn = session.connection()
    seq, prev = _lock_head(conn)
    for r in rows:
        if r.ts is None:
            r.ts = utcnow()
        seq += 1
        r.seq, r.prev_hash = seq, prev
        r.row_hash = prev = compute(r, prev)
    t = AuditChainHead.__table__
    conn.execute(update(t).where(t.c.id == HEAD_ID).values(seq=seq, last_hash=prev))


def seal_existing(db: Session) -> int:
    """First start-up with the chain: chain every pre-existing row (id order). Only runs while there is no head row,
    so rows inserted later without a hash stay unchained and make `verify` fail."""
    if db.get(AuditChainHead, HEAD_ID) is not None:
        return 0
    rows = list(db.scalars(select(AuditLog).where(AuditLog.row_hash.is_(None)).order_by(AuditLog.id)))
    seq, prev = 0, GENESIS
    for r in rows:
        if r.ts is None:
            r.ts = utcnow()
        seq += 1
        r.seq, r.prev_hash = seq, prev
        r.row_hash = prev = compute(r, prev)
    db.add(AuditChainHead(id=HEAD_ID, seq=seq, last_hash=prev, sealed_at=utcnow()))
    db.commit()
    return len(rows)


def verify(db: Session) -> dict:
    """Walk the chain. ok=False with the first broken row (id, seq) and the reason."""
    def bad(reason: str, row: Optional[AuditLog] = None, checked: int = 0) -> dict:
        return {"ok": False, "checked": checked, "broken_at_id": row.id if row else None,
                "broken_at_seq": row.seq if row else None, "reason": reason}

    unchained = db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.row_hash.is_(None)))
    first_unchained = db.scalars(select(AuditLog).where(AuditLog.row_hash.is_(None)).order_by(AuditLog.id).limit(1)).first()
    if unchained:
        return bad(f"{unchained} row(s) carry no hash (written outside PracVault)", first_unchained)
    prev, expect, n = GENESIS, 1, 0
    for r in db.scalars(select(AuditLog).order_by(AuditLog.seq)).yield_per(1000):
        if r.seq != expect:
            return bad(f"sequence gap: expected {expect}, found {r.seq} (a row was deleted or inserted)", r, n)
        if r.prev_hash != prev:
            return bad("prev_hash does not match the previous row (a row was deleted, inserted or reordered)", r, n)
        if compute(r, prev) != r.row_hash:
            return bad("row content does not match its hash (the row was edited)", r, n)
        prev, expect, n = r.row_hash, expect + 1, n + 1
    head = db.get(AuditChainHead, HEAD_ID)
    if head is not None and (head.seq != n or (n and head.last_hash != prev)):
        return {"ok": False, "checked": n, "broken_at_id": None, "broken_at_seq": n + 1,
                "reason": f"chain head says {head.seq} row(s) but {n} found (the newest rows were deleted)"}
    return {"ok": True, "checked": n, "broken_at_id": None, "broken_at_seq": None, "reason": ""}


def main(argv: list[str]) -> int:
    if argv[:1] != ["verify"]:
        print("usage: python -m app.audit_chain verify")
        return 2
    from .database import SessionLocal

    with SessionLocal() as db:
        res = verify(db)
    if res["ok"]:
        print(f"audit chain intact: {res['checked']} row(s)")
        return 0
    print(f"audit chain BROKEN at id={res['broken_at_id']} seq={res['broken_at_seq']}: {res['reason']}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
