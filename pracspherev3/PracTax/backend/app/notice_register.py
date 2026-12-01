"""Pushes PracTax notices to the shared notice register in PracHub (gap1 P1-04).

PracTax owns its notices; PracHub keeps a read-only copy so the firm sees every authority's notices in one register.
After each commit that creates, changes or deletes a notice the router calls `push` / `remove`. A push never raises
and never blocks the API: a failure is logged (no notice values in the log) and repaired by the next `sync_all`,
which the worker (`python -m app.events --loop`) runs hourly.

    python -m app.notice_register --sync     # re-push every notice now (idempotent upsert)

Empty HUB_SERVICE_KEY = nothing is sent ("not_configured"). The key needs the PracHub scope `notices:write`.
"""
from __future__ import annotations

import logging
import sys
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import Notice, TaxAppeal
from .tax import rates as R

log = logging.getLogger("practax.notice_register")
RECORD_TYPE = "notice"
TIMEOUT_S = 5.0
SCRUTINY = {"143(2)", "142(1)"}
ASSESSMENT = {"143(3)", "144", "147", "148", "148A"}
DEMAND = {"156", "245"}
STAGES = {"received": "received", "in_progress": "received", "replied": "reply_filed", "appealed": "appeal_filed",
          "closed": "closed"}

_transport: httpx.BaseTransport | None = None


def set_transport(t: httpx.BaseTransport | None) -> None:
    """Tests route register calls to an httpx.MockTransport."""
    global _transport
    _transport = t


def kind_for(section: str) -> str:
    if section in SCRUTINY:
        return "scrutiny"
    if section in ASSESSMENT:
        return "assessment"
    if section in DEMAND:
        return "demand"
    return "notice"


def _uuid_or_none(v: str | None) -> str | None:
    try:
        return str(uuid.UUID(str(v))) if v else None
    except ValueError:
        return None


def _money(v: float | None) -> str | None:
    if v is None:
        return None
    try:
        d = Decimal(str(v)).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    return str(d) if d >= 0 else None


def _iso(d: Any) -> str | None:
    return d.isoformat() if d else None


def record_url(notice_id: int) -> str:
    return f"{settings.web_url}/notices?focus={notice_id}" if settings.web_url else f"/notices?focus={notice_id}"


def payload(db: Session, n: Notice) -> dict[str, Any]:
    """The PracHub register body for one notice. Working notes never leave PracTax."""
    c = n.client
    subject = (n.description or "").strip()[:300] or f"Notice u/s {n.section}"
    return {
        "authority": "income_tax",
        "party_id": _uuid_or_none(c.party_id if c else None),
        "party_label": (c.name if c else "")[:300],
        "act": R.ACT,  # the sections PracTax tracks are numbered under the 1961 Act (default rate set)
        "section": (n.section or "")[:60],
        "kind": kind_for(n.section or ""),
        "reference_no": (n.din or "")[:120],
        "subject": subject,
        "period": f"AY {n.ay}" if n.ay else "",
        "issue_date": _iso(n.notice_date),
        "received_date": _iso(n.received_date),
        "reply_due": _iso(n.response_due_date),
        "hearing_dates": [n.hearing_date.isoformat()] if n.hearing_date else [],
        "demand_amount": _money(n.demand_amount),
        "stage": STAGES.get(n.status, "received"),
        "record_url": record_url(n.id),
        "source_status": (n.status or "")[:40],
        # source_updated_at is omitted on purpose: pushes follow the commit, so PracHub applies them in arrival order.
    }


def _url(record_id: str, record_type: str = RECORD_TYPE) -> str:
    return f"{settings.hub_url}/api/notices/sources/{settings.app_key}/{record_type}/{record_id}"


# ---- gap1 P2-02: appeals (CIT(A) / ITAT) are their own register entries, record type "appeal" (contract 12 fields) ----
APPEAL_RECORD_TYPE = "appeal"
APPEAL_STAGES = {"to_file": "order", "filed": "appeal_filed", "hearing": "hearing", "decided": "order", "withdrawn": "closed"}


def appeal_url(appeal_id: int) -> str:
    return f"{settings.web_url}/appeals?focus={appeal_id}" if settings.web_url else f"/appeals?focus={appeal_id}"


def appeal_payload(a: TaxAppeal) -> dict[str, Any]:
    """Register body for one appeal. The order is the appealed notice/order; working notes never leave PracTax."""
    from .tax import depth_rules as DR

    c = a.client
    forum = DR.APPEAL_FORUMS.get(a.forum, {})
    return {
        "authority": "income_tax",
        "party_id": _uuid_or_none(c.party_id if c else None),
        "party_label": (c.name if c else "")[:300],
        "act": R.ACT,
        "section": (a.order_section or "")[:60],
        "kind": "appeal",
        "reference_no": (a.ack_number or a.order_ref or "")[:120],
        "subject": f"Appeal to {forum.get('label', a.forum)} ({forum.get('form', '')})"[:300],
        "period": f"AY {a.ay}" if a.ay else "",
        "issue_date": _iso(a.order_date),
        "received_date": _iso(a.served_on),
        "order_date": _iso(a.order_date),
        "demand_amount": _money(a.demand_disputed),
        "appeal_level": forum.get("label", a.forum)[:80],
        "limitation_date": None if a.filed_on else _iso(a.limitation_date),
        "stage": APPEAL_STAGES.get(a.status, "order"),
        "record_url": appeal_url(a.id),
        "source_status": (a.status or "")[:40],
    }


def push_appeal(db: Session, appeal_id: int) -> str:
    """Send one appeal to the register. Same results as push(); never raises."""
    if not settings.hub_service_key:
        return "not_configured"
    try:
        a = db.get(TaxAppeal, appeal_id)
        if a is None:
            return "not_found"
        with httpx.Client(timeout=TIMEOUT_S, transport=_transport) as http:
            r = _put(http, str(appeal_id), appeal_payload(a), APPEAL_RECORD_TYPE)
        if r.status_code in (200, 201):
            return str(r.json().get("result") or ("created" if r.status_code == 201 else "updated"))
        log.warning("notice register push failed: appeal %s, HTTP %s", appeal_id, r.status_code)
    except Exception as e:  # noqa: BLE001
        log.warning("notice register push failed: appeal %s, %s", appeal_id, type(e).__name__)
    return "failed"


def remove_appeal(appeal_id: int) -> str:
    return remove(appeal_id, APPEAL_RECORD_TYPE)


def _headers() -> dict[str, str]:
    tenant = settings.pracauth_tenant_id or settings.pracauth_tenant
    return {"X-Prac-Service-Key": settings.hub_service_key, **({"X-Prac-Tenant": tenant} if tenant else {})}


def _put(http: httpx.Client, record_id: str, body: dict[str, Any], record_type: str = RECORD_TYPE) -> httpx.Response:
    r = http.put(_url(record_id, record_type), json=body, headers=_headers())
    if r.status_code == 422 and body.get("party_id") and "unknown_party" in r.text:
        # The linked party is not (or no longer) a PracHub party of this firm: keep the name only.
        r = http.put(_url(record_id, record_type), json={**body, "party_id": None}, headers=_headers())
    return r


def push(db: Session, notice_id: int) -> str:
    """Send one notice to the register. Returns created | updated | unchanged | stale | not_configured | failed |
    not_found. Never raises."""
    if not settings.hub_service_key:
        return "not_configured"
    try:
        n = db.get(Notice, notice_id)
        if n is None:
            return "not_found"
        body = payload(db, n)
        with httpx.Client(timeout=TIMEOUT_S, transport=_transport) as http:
            r = _put(http, str(notice_id), body)
        if r.status_code in (200, 201):
            return str(r.json().get("result") or ("created" if r.status_code == 201 else "updated"))
        log.warning("notice register push failed: notice %s, HTTP %s", notice_id, r.status_code)
    except Exception as e:  # noqa: BLE001  (a register outage must never break PracTax)
        log.warning("notice register push failed: notice %s, %s", notice_id, type(e).__name__)
    return "failed"


def remove(notice_id: int, record_type: str = RECORD_TYPE) -> str:
    """Tell the register the notice (or appeal) was deleted (PracHub keeps it, marked removed). Never raises."""
    if not settings.hub_service_key:
        return "not_configured"
    try:
        with httpx.Client(timeout=TIMEOUT_S, transport=_transport) as http:
            r = http.delete(_url(str(notice_id), record_type), headers=_headers())
        if r.status_code in (200, 204, 404):
            return "removed" if r.status_code != 404 else "not_found"
        log.warning("notice register remove failed: notice %s, HTTP %s", notice_id, r.status_code)
    except Exception as e:  # noqa: BLE001
        log.warning("notice register remove failed: notice %s, %s", notice_id, type(e).__name__)
    return "failed"


def sync_all(db: Session) -> dict[str, int]:
    """Re-push every notice (idempotent upsert). Repairs pushes that failed. Returns counts per result."""
    counts: dict[str, int] = {}
    if not settings.hub_service_key:
        return {"not_configured": 1}
    for nid in db.scalars(select(Notice.id).order_by(Notice.id)).all():
        res = push(db, nid)
        counts[res] = counts.get(res, 0) + 1
    for aid in db.scalars(select(TaxAppeal.id).order_by(TaxAppeal.id)).all():   # gap1 P2-02
        res = push_appeal(db, aid)
        counts[res] = counts.get(res, 0) + 1
    return counts


def main(argv: list[str]) -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    if "--sync" not in argv:
        print(__doc__)
        return
    from .database import SessionLocal

    with SessionLocal() as db:
        print(sync_all(db))


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1:])
