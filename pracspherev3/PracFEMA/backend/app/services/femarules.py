"""FEMA reporting due dates and the late submission fee (RBI Master Direction - Reporting under FEMA, NDI Rules 2019,
OI Rules / Directions 2022, ECB Master Direction). Pure functions, table-tested.

Due dates:
* FC-GPR, CN, DI, ESOP, LLP-I: 30 days from the issue / investment / contribution.  FC-TRS, LLP-II: 60 days from the transfer
  or the receipt of funds, whichever is earlier (enter that date as the trigger).
* Form OI (overseas investment) and its disinvestment: 30 days from the investment / receipt of proceeds.
* FLA return: 15 July after the financial year.  APR (overseas investment): 31 December after the financial year.
* ECB-2: within 7 working days from the end of the month.  Form ECB: before the first drawdown (the trigger date).
* FDI inflow: shares must be issued within 60 days of receipt, otherwise refunded within the next 15 days.

Late submission fee (LSF), RBI A.P. (DIR Series) Circular 16 of 30 September 2022:
* fixed only, INR 7,500: FLA, APR (ODI Part II), and other periodic returns that do not capture flows;
* INR 7,500 + 0.025% x A x n for the rest (FC-GPR, FC-TRS, ESOP, LLP, CN, DI, Form OI, ECB, ECB-2 ...), where A is the
  amount involved (ECB-2: the larger of gross inflow and outflow) and n the delay in years, rounded up to the month and
  expressed to 2 decimals; never more than 100% of A (rounded up to the hundred);
* available only up to 3 years from the due date; beyond that the contravention has to be compounded.
This is an estimate for planning; the AD bank / RBI states the amount payable.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from decimal import ROUND_UP, Decimal

from .dates import add_working_days, add_years, fy_start, fy_valid, month_end

FORMS: dict[str, dict] = {
    "FC-GPR": {"label": "FC-GPR: issue of capital instruments to a person resident outside India", "days": 30, "trigger": "Allotment date",
               "template": "fc_gpr"},
    "FC-TRS": {"label": "FC-TRS: transfer between a resident and a non-resident", "days": 60,
               "trigger": "Transfer or receipt of funds, whichever is earlier", "template": "fc_trs"},
    "CN": {"label": "Form CN: convertible notes issued / transferred", "days": 30, "trigger": "Issue date", "template": "firms_other"},
    "DI": {"label": "Form DI: downstream investment", "days": 30, "trigger": "Date of investment", "template": "firms_other"},
    "ESOP": {"label": "Form ESOP: employee stock options / sweat equity to non-residents", "days": 30, "trigger": "Issue date",
             "template": "firms_other"},
    "LLP-I": {"label": "Form LLP (I): capital contribution / profit share acquired", "days": 30, "trigger": "Receipt of consideration",
              "template": "firms_other"},
    "LLP-II": {"label": "Form LLP (II): transfer of capital contribution / profit share", "days": 60, "trigger": "Transfer / receipt",
               "template": "firms_other"},
    "OI": {"label": "Form OI: overseas investment", "days": 30, "trigger": "Date of investment", "template": "odi_form"},
    "OI-DIS": {"label": "Form OI (disinvestment) / ODI Part", "days": 30, "trigger": "Receipt of disinvestment proceeds", "template": "odi_form"},
    "FLA": {"label": "FLA: annual return on foreign liabilities and assets", "annual": "07-15", "template": "fla"},
    "APR": {"label": "APR: annual performance report (overseas investment)", "annual": "12-31", "template": "odi_apr"},
    "ECB-2": {"label": "ECB-2: monthly return on external commercial borrowings", "monthly_working_days": 7, "template": "ecb2"},
    "ECB": {"label": "Form ECB: loan registration number (before the first drawdown)", "days": 0, "trigger": "Planned first drawdown",
            "template": "firms_other"},
}
TXN_FORM = {"share_allotment": "FC-GPR", "share_transfer": "FC-TRS", "convertible_notes": "CN", "downstream_investment": "DI",
            "esop_issue": "ESOP", "odi_investment": "OI", "odi_disinvestment": "OI-DIS", "llp_contribution": "LLP-I", "llp_transfer": "LLP-II"}
FDI_ALLOT_DAYS = 60
FDI_REFUND_DAYS = 15
LSF_BASE = Decimal("7500")
LSF_RATE = Decimal("0.00025")


def due_date(form: str, *, trigger: date | None = None, period: str = "") -> date | None:
    f = FORMS.get(form)
    if f is None:
        raise ValueError(f"unknown form {form}")
    if "annual" in f:
        if not fy_valid(period):
            return None
        m, d = (int(x) for x in f["annual"].split("-"))
        return date(fy_start(period).year + 1, m, d)
    if "monthly_working_days" in f:
        if len(period) != 7 or period[4] != "-":
            return None
        end = month_end(date(int(period[:4]), int(period[5:7]), 1))
        return add_working_days(end, f["monthly_working_days"])
    if trigger is None:
        return None
    return trigger + timedelta(days=f["days"])


def delay_years(due: date, filed: date) -> Decimal:
    """Delay in years, rounded up to the next whole month, to 2 decimals (0 when not late)."""
    if filed <= due:
        return Decimal("0")
    months = (filed.year - due.year) * 12 + (filed.month - due.month)
    if filed.day > due.day:
        months += 1
    months = max(months, 1)
    return (Decimal(months) / Decimal(12)).quantize(Decimal("0.01"), rounding=ROUND_UP)


FIXED_ONLY = {"FLA", "APR"}
LSF_MAX_YEARS = 3


def lsf(due: date, filed: date | None, amount_inr: float | Decimal = 0, today: date | None = None, form: str = "") -> dict:
    end = filed or today
    if end is None or end <= due:
        return {"late": False, "years": 0.0, "fee": 0.0, "flat": form in FIXED_ONLY, "beyond_lsf": False}
    n = delay_years(due, end)
    a = Decimal(str(amount_inr or 0))
    flat = form in FIXED_ONLY or a <= 0
    fee = LSF_BASE if flat else LSF_BASE + LSF_RATE * a * n
    if not flat:
        cap = Decimal(math.ceil(a / 100) * 100)
        fee = min(fee, cap)
    beyond = end > add_years(due, LSF_MAX_YEARS)
    return {"late": True, "years": float(n), "fee": float(Decimal(math.ceil(fee))), "flat": flat, "beyond_lsf": beyond}


def fdi_deadlines(received: date) -> dict:
    allot = received + timedelta(days=FDI_ALLOT_DAYS)
    return {"allot_by": allot, "refund_by": allot + timedelta(days=FDI_REFUND_DAYS)}


def filing_status(due: date, filed: date | None, acknowledged: date | None, today: date) -> str:
    if acknowledged:
        return "acknowledged"
    if filed:
        return "filed" if filed <= due else "filed_late"
    if today > due:
        return "overdue"
    return "due" if (due - today).days <= 30 else "not_due"
