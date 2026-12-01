"""Cross-module services: calendar events with completion status (used by calendar + dashboard)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from . import compliance_engine as CE
from .models import CalendarCompletion, Client, ITRFiling, TDSEntry, TDSReturn
from .tax import compliance_calendar as CAL
from .tax import itr as I
from .tax import rates as R
from .tax import tds as T
from .tax.util import prev_fy  # noqa: F401  (re-exported for routers)


def profile_of(c: Client) -> dict:
    return {
        "entity_type": c.entity_type, "advance_tax_applicable": c.advance_tax_applicable,
        "is_tds_deductor": c.is_tds_deductor, "tds_forms": [f for f in c.tds_forms.split(",") if f] or ["26Q"],
        "tax_audit_applicable": c.tax_audit_applicable, "tp_applicable": c.tp_applicable,
        "has_business_income": c.has_business_income,
    }


def events_for(db: Session, clients: list[Client], fys: list[str], today: date) -> list[dict]:
    ids = [c.id for c in clients]
    if not ids:
        return []
    completions = {(x.client_id, x.event_key): x for x in
                   db.query(CalendarCompletion).filter(CalendarCompletion.client_id.in_(ids)).all()}
    itrs = {(r.client_id, r.ay): r for r in db.query(ITRFiling).filter(ITRFiling.client_id.in_(ids), ITRFiling.is_revised.is_(False)).all()}
    rets = {(r.client_id, r.fy, r.quarter, r.form): r for r in db.query(TDSReturn).filter(TDSReturn.client_id.in_(ids)).all()}
    entries = db.query(TDSEntry).filter(TDSEntry.client_id.in_(ids)).all()
    by_month: dict[tuple, list[TDSEntry]] = {}
    forms_with_entries: dict[tuple, set[str]] = {}  # (client, fy, quarter) -> return forms that have deductions
    for e in entries:
        by_month.setdefault((e.client_id, e.deduction_date.year, e.deduction_date.month), []).append(e)
        if e.section in R.TDS_SECTIONS:
            forms_with_entries.setdefault((e.client_id, e.fy, T.quarter_of(e.deduction_date)), set()).add(R.TDS_SECTIONS[e.section]["form"])

    out: list[dict] = []
    for c in clients:
        for fy in fys:
            for ev in CE.apply_tax(CAL.generate(profile_of(c), fy), profile_of(c), fy):  # gap1 P1-07 engine dates
                comp = completions.get((c.id, ev["key"]))
                completed, how = bool(comp), ("manual" if comp else None)
                cat = ev["category"]
                if not completed and cat == "itr":
                    r = itrs.get((c.id, ev.get("ay")))
                    if r and r.status in I.DONE_STATUSES:
                        completed, how = True, "itr_tracker"
                elif not completed and cat == "tds_return":
                    r = rets.get((c.id, fy, ev["quarter"], ev["form"]))
                    if r and r.status in ("filed", "processed"):
                        completed, how = True, "tds_tracker"
                elif not completed and cat == "tds_certificate":
                    if ev["code"] == "16":  # Form 16: issued when the 24Q Q4 return records the issue date
                        r = rets.get((c.id, fy, "Q4", "24Q"))
                        ok = bool(r and r.certificates_issued_date)
                    else:  # Form 16A for the quarter: every 26Q/27Q return with deductions that quarter records an issue date
                        q = ev["code"].split("-")[1]
                        need = forms_with_entries.get((c.id, fy, q), set()) & {"26Q", "27Q"}
                        rs = [rets.get((c.id, fy, q, f)) for f in sorted(need)]
                        ok = bool(rs) and all(r is not None and r.certificates_issued_date for r in rs)
                    if ok:
                        completed, how = True, "tds_tracker"
                elif not completed and cat == "tds_deposit":
                    y, m = (int(x) for x in ev["code"].split("-"))
                    es = [e for e in by_month.get((c.id, y, m), []) if e.tds_deducted > 0]
                    if es and all(e.challan_id for e in es):
                        completed, how = True, "tds_register"
                status = CAL.classify(ev["due_date"], completed, today)
                out.append({**ev, "client_id": c.id, "client_name": c.name, "client_pan": c.pan, "fy": fy,
                            "status": status, "completed_via": how,
                            "completed_on": comp.completed_on if comp else None,
                            "days_left": (ev["due_date"] - today).days})
    out.sort(key=lambda e: (e["due_date"], e["client_name"], e["category"]))
    return out
