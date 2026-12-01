"""GST appeals and statutory time limits (gap1 P2-01). Pure: no DB, FastAPI or settings imports.

Every number comes from the rate set (`gst/rates.py`, cited, UNVERIFIED): appeal periods (CGST Act s.107, s.112),
pre-deposit (s.107(6), s.112(8), IGST Act s.20), registration time limits (s.25, s.30, Rules 19-23). Outputs say they are
unverified; a professional must confirm before a figure or a date is relied on.
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal

from .rates import APPEAL_LIMITS, CITATIONS, PRE_DEPOSIT, PRE_DEPOSIT_PENALTY_ONLY_PCT
from .tax import D, q2

HEADS = ("igst", "cgst", "sgst", "cess")
LEVELS = {"first_appeal": "First appeal to the Appellate Authority (APL-01)",
          "tribunal": "Appeal to the GST Appellate Tribunal (APL-05)"}
UNVERIFIED = "Statutory value from the GST rate set - UNVERIFIED until a professional signs it off."


def add_months(d: date, n: int) -> date:
    """Same day n months later; the last day of the month when that day does not exist (31 Jan + 1 month = 28/29 Feb)."""
    idx = d.year * 12 + (d.month - 1) + n
    y, m = idx // 12, idx % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def add_working_days(d: date, n: int) -> date:
    """n working days after d, counting Monday to Friday only. Public holidays are not known (guidance says so)."""
    out, left = d, n
    while left > 0:
        out += timedelta(days=1)
        if out.weekday() < 5:
            left -= 1
    return out


def appeal_limitation(level: str, communicated_on: date) -> dict:
    """Last day to appeal and the further period within which a delay can be condoned."""
    if level not in APPEAL_LIMITS:
        raise ValueError(f"level must be one of {', '.join(APPEAL_LIMITS)}")
    months, condone = APPEAL_LIMITS[level]
    return {"level": level, "level_label": LEVELS[level], "communicated_on": communicated_on.isoformat(),
            "months": months, "due_date": add_months(communicated_on, months).isoformat(),
            "condone_months": condone, "condonable_until": add_months(communicated_on, months + condone).isoformat(),
            "citation": CITATIONS["APPEAL_LIMITS"], "verified": False, "warning": UNVERIFIED}


def pre_deposit(level: str, disputed: dict | None = None, admitted=0, penalty_only: bool = False, penalty=0) -> dict:
    """Pre-deposit to file an appeal.

    Tax orders: the admitted amount in full (tax, interest, fine, fee, penalty the taxpayer accepts) plus the level's
    percentage of the disputed TAX per head, each head capped (CGST and SGST each, IGST double). Interest and penalty in
    dispute need no pre-deposit. At the Tribunal the percentage is in addition to what was paid at the first appeal.
    Penalty-only orders under s.129(3): a percentage of the penalty, nothing else.
    """
    if level not in PRE_DEPOSIT:
        raise ValueError(f"level must be one of {', '.join(PRE_DEPOSIT)}")
    pct, caps = PRE_DEPOSIT[level]
    if penalty_only:
        amt = q2(D(penalty) * PRE_DEPOSIT_PENALTY_ONLY_PCT / 100)
        return {"level": level, "penalty_only": True, "percent": float(PRE_DEPOSIT_PENALTY_ONLY_PCT), "penalty": float(q2(D(penalty))),
                "heads": {}, "admitted": 0.0, "disputed_part": float(amt), "total": float(amt), "capped": [],
                "explanation": [f"Penalty-only order under s.129(3): {PRE_DEPOSIT_PENALTY_ONLY_PCT}% of the penalty "
                                f"(Rs {q2(D(penalty))}) = Rs {amt}."],
                "citation": CITATIONS["PRE_DEPOSIT_PENALTY_ONLY_PCT"], "verified": False, "warning": UNVERIFIED}
    disputed = disputed or {}
    heads, capped, part = {}, [], Decimal("0")
    for h in HEADS:
        base = q2(D(disputed.get(h) or 0))
        if base < 0:
            raise ValueError(f"disputed {h} cannot be negative")
        raw = q2(base * pct / 100)
        cap = caps.get(h)
        amt = min(raw, cap) if cap is not None else raw
        if cap is not None and raw > cap:
            capped.append(h)
        heads[h] = {"disputed_tax": float(base), "percent": float(pct), "deposit": float(amt),
                    "cap": float(cap) if cap is not None else None}
        part += amt
    adm = q2(D(admitted or 0))
    if adm < 0:
        raise ValueError("admitted amount cannot be negative")
    total = q2(adm + part)
    expl = [f"Admitted amount paid in full: Rs {adm}.",
            f"{pct}% of the tax still in dispute: Rs {q2(part)}" + (f" (capped for {', '.join(h.upper() for h in capped)})" if capped else "") + ".",
            "Interest and penalty in dispute need no pre-deposit."]
    if level == "tribunal":
        expl.append("At the Tribunal this is in addition to the pre-deposit already paid at the first appeal.")
    if (disputed.get("cess") or 0):
        expl.append("Cess: no separate cap is modelled - VERIFY.")
    return {"level": level, "penalty_only": False, "percent": float(pct), "heads": heads, "admitted": float(adm),
            "disputed_part": float(q2(part)), "total": float(total), "capped": capped, "explanation": expl,
            "citation": CITATIONS["PRE_DEPOSIT"], "verified": False, "warning": UNVERIFIED}
