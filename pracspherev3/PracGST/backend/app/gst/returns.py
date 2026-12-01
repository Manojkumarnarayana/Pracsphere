"""Return due dates, status workflow, late-fee and interest calculators. Pure functions.

All statutory figures are CONFIGURABLE constants below and must be verified against current notifications.
"""
from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal

from .periods import add_months, fy_periods, parse_period
from .rates import (ANNUAL_DUE, CRORE, DUE_DAY, GSTR4_LATE_FEE, GSTR9_LATE_FEE, GSTR9C_TURNOVER_LIMIT, INTEREST_RATE,
                    INTEREST_RATE_ITC, LATE_FEE_CAP_MONTHLY, LATE_FEE_CAP_NIL, LATE_FEE_NIL_PER_DAY, LATE_FEE_OTHER,
                    LATE_FEE_PER_DAY, QRMP_22ND_STATES)
from .tax import D, q2

STATUSES = ["not_started", "in_progress", "ready_to_file", "filed"]  # DERIVED from the checklist, never set by hand

# Checklist (PLATFORM HARD RULE 3): every return is a set of steps that can be ticked in any order. Order below is
# display order only. The only locks are the maker-checker rule and evidence a step itself needs (see LOCKS).
STEP_LABELS = {
    "data_ready": "Sales and purchase records complete for the period",
    "recon_done": "GSTR-2B reconciled",
    "figures_prepared": "Return figures prepared",
    "reviewed": "Reviewed and approved by a second person",
    "tax_paid": "Tax payable paid (cash ledger / set-off)",
    "filed": "Filed on the GST portal (ARN recorded)",
}
LOCKS = {
    "reviewed": "Approval needs the prepared figures to review, and the approver must be a different person from the "
                "preparer (maker-checker).",
    "filed": "Filing opens after a second person has approved the return (maker-checker) and needs the ARN.",
}


def steps_for_type(return_type: str) -> list[str]:
    steps = ["data_ready"]
    if return_type == "GSTR-3B":
        steps.append("recon_done")
    steps += ["figures_prepared", "reviewed"]
    if return_type in ("GSTR-3B", "CMP-08", "GSTR-5", "GSTR-7", "GSTR-8", "GSTR-10"):
        steps.append("tax_paid")
    steps.append("filed")
    return steps


def derive_status(done: set[str]) -> str:
    """not_started (nothing ticked) | in_progress | ready_to_file (approved, not filed) | filed."""
    if "filed" in done:
        return "filed"
    if "reviewed" in done:
        return "ready_to_file"
    return "in_progress" if done else "not_started"


def legacy_steps(status: str, return_type: str) -> list[str]:
    """Steps to treat as done for a row created before checklists existed (status only)."""
    steps = steps_for_type(return_type)
    if status == "filed":
        return steps
    if status == "ready_to_file":
        return [s for s in steps if s in ("data_ready", "recon_done", "figures_prepared", "reviewed")]
    if status == "in_progress":
        return ["data_ready"]
    return []


# Interest, late fees, caps and due days come from the rate set (gst/rates.py, cited, UNVERIFIED - gap1 P0-07).


def _cap_monthly_returns(turnover: Decimal, is_nil: bool) -> Decimal:
    if is_nil:
        return LATE_FEE_CAP_NIL
    for limit, cap in LATE_FEE_CAP_MONTHLY:
        if limit is None or turnover <= limit:
            return cap
    return LATE_FEE_CAP_MONTHLY[-1][1]


def _gstr9_fee(turnover: Decimal) -> tuple[Decimal, Decimal]:
    """(per-day total, cap as fraction of turnover)"""
    for limit, per_day, frac in GSTR9_LATE_FEE:
        if limit is None or turnover <= limit:
            return per_day, frac
    return GSTR9_LATE_FEE[-1][1], GSTR9_LATE_FEE[-1][2]


def days_late(due: date, filed: date | None, today: date | None = None) -> int:
    end = filed or today or date.today()
    return max((end - due).days, 0)


def late_fee(return_type: str, due: date, filed: date | None, is_nil: bool = False, turnover=0,
             today: date | None = None) -> dict:
    """Late fee (INR) split into CGST/SGST halves. GSTR-9C attracts no separate late fee in this model."""
    n = days_late(due, filed, today)
    turnover = D(turnover)
    if n == 0 or return_type == "GSTR-9C":
        return {"days": n, "per_day": 0, "cap": 0, "late_fee": Decimal("0.00"), "cgst": Decimal("0.00"), "sgst": Decimal("0.00")}
    if return_type in LATE_FEE_PER_DAY:
        per_day = (LATE_FEE_NIL_PER_DAY if is_nil else LATE_FEE_PER_DAY)[return_type]
        cap = _cap_monthly_returns(turnover, is_nil)
    elif return_type == "GSTR-11":  # a refund statement: no late fee modelled
        return {"days": n, "per_day": 0, "cap": 0, "late_fee": Decimal("0.00"), "cgst": Decimal("0.00"), "sgst": Decimal("0.00")}
    elif return_type in LATE_FEE_OTHER:  # GSTR-5/6/7/8/10
        per_day, cap = LATE_FEE_OTHER[return_type]
    elif return_type == "GSTR-4":
        per_day = GSTR4_LATE_FEE["per_day_nil"] if is_nil else GSTR4_LATE_FEE["per_day"]
        cap = GSTR4_LATE_FEE["cap_nil"] if is_nil else GSTR4_LATE_FEE["cap"]
    elif return_type == "GSTR-9":
        per_day, frac = _gstr9_fee(turnover)
        cap = q2(turnover * frac) if turnover > 0 else Decimal("0")
    else:
        raise ValueError(f"Unknown return type {return_type}")
    # GSTR-9 with unknown turnover (cap 0) is left uncapped so the user notices and sets turnover.
    fee = q2(min(per_day * n, cap)) if cap > 0 else q2(per_day * n)
    half = q2(fee / 2)
    return {"days": n, "per_day": float(per_day), "cap": float(cap), "late_fee": fee, "cgst": half, "sgst": fee - half}


def interest(tax_amount, due: date, paid: date | None, rate=INTEREST_RATE, today: date | None = None) -> dict:
    n = days_late(due, paid, today)
    amt = q2(D(tax_amount) * D(rate) / 100 * n / 365) if n else Decimal("0.00")
    return {"days": n, "rate": float(rate), "tax_amount": float(q2(tax_amount)), "interest": amt}


def _date_in(period: str, day: int, plus_months: int) -> date:
    p = add_months(period, plus_months)
    m, y = int(p[:2]), int(p[2:])
    return date(y, m, min(day, calendar.monthrange(y, m)[1]))


def due_date(return_type: str, period: str, tp_state: str = "", quarterly: bool = False, fy: str | None = None) -> date:
    """Statutory due date (no holiday adjustment). `period` is MMYYYY (quarter-end month for quarterly);
    annual returns pass fy like '2025-26' via `period`."""
    if return_type in ANNUAL_DUE:  # GSTR-9 / 9C / GSTR-4 (composition annual return)
        fy = fy or period
        m, d = ANNUAL_DUE[return_type]
        return date(int(fy[:4]) + 1, m, d)
    parse_period(period)
    if return_type == "GSTR-1":
        return _date_in(period, DUE_DAY["GSTR-1_quarterly" if quarterly else "GSTR-1"], 1)
    if return_type == "GSTR-3B":
        if not quarterly:
            return _date_in(period, DUE_DAY["GSTR-3B"], 1)
        return _date_in(period, DUE_DAY["GSTR-3B_qrmp_22" if tp_state in QRMP_22ND_STATES else "GSTR-3B_qrmp_24"], 1)
    if return_type in ("CMP-08", "GSTR-5", "GSTR-11", "GSTR-6", "GSTR-7", "GSTR-8"):
        return _date_in(period, DUE_DAY[return_type], 1)
    raise ValueError(f"Unknown return type {return_type}")


def required_returns(registration_type: str, filing_frequency: str) -> list[str]:
    if registration_type == "composition":
        return ["CMP-08", "GSTR-4"]  # composition taxpayers file the GSTR-4 annual return, not GSTR-9
    if registration_type == "non_resident":
        return ["GSTR-5"]  # monthly return covering supplies, imports and tax (no GSTR-1/3B/9)
    if registration_type == "uin":
        return ["GSTR-11"]  # quarterly statement of inward supplies for the refund claim
    return ["GSTR-1", "GSTR-3B", "GSTR-9", "GSTR-9C"]


def schedule_for_fy(registration_type: str, filing_frequency: str, tp_state: str, fy: str,
                    aggregate_turnover=0, ecom_operator: bool = False, tds_deductor: bool = False,
                    isd: bool = False) -> list[dict]:
    quarterly = filing_frequency == "quarterly" or registration_type == "qrmp"
    periods = fy_periods(fy)
    out = []
    types = required_returns(registration_type, filing_frequency) + (["GSTR-8"] if ecom_operator else []) + (["GSTR-7"] if tds_deductor else []) + (["GSTR-6"] if isd else [])
    for rt in types:
        if rt in ("GSTR-9", "GSTR-9C", "GSTR-4"):
            if rt == "GSTR-9C" and D(aggregate_turnover) <= GSTR9C_TURNOVER_LIMIT:
                continue  # 9C reconciliation statement is only needed above Rs 5 crore (verify)
            out.append({"return_type": rt, "period": fy, "due_date": due_date(rt, fy, fy=fy)})
        elif rt == "GSTR-11":
            for p in periods:
                if int(p[:2]) in (6, 9, 12, 3):
                    out.append({"return_type": rt, "period": p, "due_date": due_date(rt, p)})
        elif rt in ("GSTR-5", "GSTR-6", "GSTR-7", "GSTR-8"):
            for p in periods:
                out.append({"return_type": rt, "period": p, "due_date": due_date(rt, p)})
        elif rt == "CMP-08":
            for p in periods:
                if int(p[:2]) in (6, 9, 12, 3):
                    out.append({"return_type": rt, "period": p, "due_date": due_date(rt, p)})
        else:
            for p in periods:
                if quarterly and rt in ("GSTR-1", "GSTR-3B"):
                    if int(p[:2]) in (6, 9, 12, 3):
                        out.append({"return_type": rt, "period": p, "due_date": due_date(rt, p, tp_state, True)})
                else:
                    out.append({"return_type": rt, "period": p, "due_date": due_date(rt, p, tp_state, False)})
    return out



def apply_override(item: dict, overrides: dict[str, dict], tp_state: str) -> dict:
    """Notified due-date extension: overrides["<type>:<period>"] = {"due": "YYYY-MM-DD", "states": [codes] or []}."""
    o = overrides.get(f"{item['return_type']}:{item['period']}")
    if o and (not o.get("states") or tp_state in o["states"]):
        item = {**item, "due_date": date.fromisoformat(o["due"])}
    return item
