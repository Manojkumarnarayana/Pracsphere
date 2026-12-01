"""PracAudit's business rules as pure functions (spec 05). No database, no HTTP: every function here is table-tested.

Dates are IST calendar dates (Asia/Kolkata). Statutory periods are defaults from spec 05 and can be changed here or in
rule tables without touching the callers.
"""
from __future__ import annotations

import calendar
import re
import unicodedata
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def today_ist(now: datetime | None = None) -> date:
    return (now or datetime.now(IST)).astimezone(IST).date()


def add_months(d: date, months: int) -> date:
    """Calendar months; the day is clipped to the last day of the target month (31 Jan + 1 month = 28/29 Feb)."""
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def add_years(d: date, years: int) -> date:
    return add_months(d, 12 * years)


# ---------------- UDIN (s3) ----------------
UDIN_RE = re.compile(r"^\d{2}\d{6}[A-Z0-9]{10}$")


def udin_valid(udin: str | None) -> bool:
    return bool(udin) and bool(UDIN_RE.fullmatch(udin or ""))


# ---------------- auditor appointments (s1) ----------------
FIRST_AUDITOR_DAYS = 30
FIRST_AUDITOR_MEMBERS_DAYS = 90
ADT1_DAYS = 15
CASUAL_VACANCY_DAYS = 30
RESIGNATION_MEMBERS_MONTHS = 3
TERM_YEARS = 5
ROTATION_LIMIT_YEARS = {"individual": 5, "firm": 10}
COOLING_OFF_YEARS = 5


def appointment_deadlines(*, appointment_type: str, incorporation_date: date | None = None,
                          board_meeting_date: date | None = None, general_meeting_date: date | None = None,
                          vacancy_date: date | None = None, vacancy_from_resignation: bool = False) -> list[dict]:
    """APT-03: statutory deadlines with the trigger they come from."""
    out: list[dict] = []
    if appointment_type == "first" and incorporation_date:
        out.append({"kind": "first_auditor_board", "label": "Board appoints the first auditor (s.139(6))",
                    "trigger": incorporation_date, "due": incorporation_date + timedelta(days=FIRST_AUDITOR_DAYS)})
        out.append({"kind": "first_auditor_members", "label": "Members appoint at an EGM if the board did not (s.139(6))",
                    "trigger": incorporation_date, "due": incorporation_date + timedelta(days=FIRST_AUDITOR_MEMBERS_DAYS)})
    if appointment_type == "casual_vacancy" and vacancy_date:
        out.append({"kind": "casual_vacancy", "label": "Board fills the casual vacancy (s.139(8))", "trigger": vacancy_date,
                    "due": vacancy_date + timedelta(days=CASUAL_VACANCY_DAYS)})
        if vacancy_from_resignation and board_meeting_date:
            out.append({"kind": "casual_vacancy_members", "label": "Members approve the appointment (resignation vacancy)",
                        "trigger": board_meeting_date, "due": add_months(board_meeting_date, RESIGNATION_MEMBERS_MONTHS)})
    meeting = general_meeting_date or (board_meeting_date if appointment_type in ("first", "casual_vacancy") else None)
    if meeting:
        out.append({"kind": "adt1", "label": "File ADT-1 (s.139(1), Rule 4(2))", "trigger": meeting,
                    "due": meeting + timedelta(days=ADT1_DAYS)})
    return out


ROTATION_CLASSES = {"listed", "unlisted_public_large", "private_large", "large_borrowings"}
CRORE = Decimal(10_000_000)


def rotation_applicable(attrs: dict[str, Any] | None) -> bool | None:
    """s.139(2) with Rule 5. None when the data needed to decide is missing ("unknown", never a silent pass)."""
    a = attrs or {}
    cls = a.get("company_class")
    if cls:
        return cls in ROTATION_CLASSES
    if a.get("listed") is True:
        return True
    kind, capital, borrowings = a.get("company_kind"), a.get("paid_up_capital"), a.get("borrowings")
    if borrowings is not None and Decimal(str(borrowings)) >= 50 * CRORE:
        return True
    if kind == "public" and capital is not None:
        return Decimal(str(capital)) >= 10 * CRORE
    if kind == "private" and capital is not None:
        return Decimal(str(capital)) >= 50 * CRORE
    if a.get("listed") is False and kind in ("public", "private") and capital is not None and borrowings is not None:
        return False
    return None


def rotation_check(attrs: dict[str, Any] | None, auditor_kind: str, consecutive_years: int,
                   years_since_last_term_ended: int | None = None) -> dict:
    """APT-06. `consecutive_years` counts the year being appointed for."""
    applies = rotation_applicable(attrs)
    if applies is None:
        return {"result": "unknown", "message": "Company class, listing, paid-up capital or borrowings not known in PracHub; "
                                                 "rotation cannot be checked"}
    if not applies:
        return {"result": "not_applicable", "message": "Rotation under s.139(2) does not apply to this company"}
    limit = ROTATION_LIMIT_YEARS.get(auditor_kind, 5)
    if years_since_last_term_ended is not None and years_since_last_term_ended < COOLING_OFF_YEARS:
        return {"result": "warning", "message": f"Cooling-off period: {COOLING_OFF_YEARS} years must pass after rotation "
                                                f"(only {years_since_last_term_ended} so far)"}
    if consecutive_years > limit:
        return {"result": "warning", "message": f"An {'audit firm' if auditor_kind == 'firm' else 'individual auditor'} may audit "
                                                f"for at most {limit} consecutive years; this would be year {consecutive_years}"}
    return {"result": "ok", "message": f"Year {consecutive_years} of at most {limit}"}


# ---------------- engagement lifecycle (s2) ----------------
# HARD RULE 3: the engagement lifecycle is a checklist, not a pipeline. Planning, fieldwork and review are markers
# that can be set in any order (jobs are picked up halfway, work runs in parallel); what is missing for each is shown
# as a hint, never as a gate. The only locks are evidence on the action itself and maker-checker:
#   signed_off  needs the partner's sign-off action (opinion, UDIN) with every work paper cleared (reviewer approved),
#               review notes closed, representation letter and EQCR where required; from any working status
#               (gap1 P1-05: no longer only from "review");
#   issued      needs an issued deliverable and a prior sign-off (steps after the review open only once approved);
#   closed      needs the sign-off (maker-checker), an issued report deliverable (evidence) and high-risk findings dealt
#               with; it no longer waits for a separate "issued" status step (gap1 P1-05).
WORKING = {"planning", "fieldwork", "review"}
TRANSITIONS = {
    "planning": (WORKING - {"planning"}) | {"on_hold", "cancelled"},
    "fieldwork": (WORKING - {"fieldwork"}) | {"on_hold", "cancelled"},
    "review": (WORKING - {"review"}) | {"signed_off", "on_hold", "cancelled"},  # signed_off only through /signoff
    "signed_off": {"issued", "closed"},
    "issued": {"closed"},
    "on_hold": WORKING | {"cancelled"},
    "closed": set(),
    "cancelled": set(),
}
LOCKED = {"signed_off", "issued", "closed"}
HINT_ONLY = {"fieldwork", "review"}  # conditions shown as guidance ("usually done before ..."), not enforced


def transition_allowed(frm: str, to: str) -> bool:
    return to in TRANSITIONS.get(frm, set())


# ---------------- notices (s8) ----------------
def notice_due_level(status: str, due: date | None, today: date) -> str:
    if status in ("closed", "dropped"):
        return "none"
    if due is None:
        return "ok"
    days = (due - today).days
    if days < 0:
        return "overdue"
    if days == 0:
        return "due_today"
    if days <= 3:
        return "due_3d"
    if days <= 7:
        return "due_7d"
    return "ok"


DUE_LEVELS = ["overdue", "due_today", "due_3d", "due_7d", "ok", "none"]


# ---------------- DSC (s9) ----------------
def dsc_level(expiry: date, today: date) -> str:
    days = (expiry - today).days
    if days < 0:
        return "expired"
    if days <= 7:
        return "7d"
    if days <= 15:
        return "15d"
    if days <= 30:
        return "30d"
    return "ok"


DSC_LEVELS = ["expired", "7d", "15d", "30d", "ok"]


def mask_pan(pan_last4: str) -> str:
    """PAN shown as XXXXX1234X: only the last four characters (digits 6-9 and the check letter) are kept."""
    return ("XXXXXX" + pan_last4)[-10:] if pan_last4 else ""


PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def mask_email(e: str) -> str:
    if "@" not in e:
        return ""
    name, dom = e.split("@", 1)
    return (name[:2] + "***@" + dom) if name else ""


def mask_mobile(m: str) -> str:
    digits = re.sub(r"\D", "", m or "")
    return ("XXXXXX" + digits[-4:]) if len(digits) >= 4 else ""


# ---------------- knowledge base slugs (s11) ----------------
def inr(amount: float | int | Decimal) -> str:
    """NFR-12: Indian digit grouping, e.g. 1234567 -> ₹12,34,567."""
    n = int(round(float(amount or 0)))
    sign, digits = ("-" if n < 0 else ""), str(abs(n))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups) + "," + tail
    return f"₹{sign}{digits}"


def slugify(title: str, max_len: int = 80) -> str:
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = re.sub(r"-{2,}", "-", s)[:max_len].strip("-")
    return s or "article"


def unique_slug(base: str, taken: set[str], max_len: int = 80) -> str:
    if base not in taken:
        return base
    n = 2
    while True:
        cand = f"{base[: max_len - len(str(n)) - 1]}-{n}"
        if cand not in taken:
            return cand
        n += 1


# ---------------- CARO 2020 applicability (s5) ----------------
def caro_suggestion(attrs: dict[str, Any] | None, *, paid_up_plus_reserves: Decimal | None = None,
                    borrowings: Decimal | None = None, revenue: Decimal | None = None) -> dict:
    """Suggest whether CARO 2020 applies. A partner confirms; this never forces the flag."""
    a = attrs or {}
    if a.get("entity_type") not in (None, "", "company"):
        return {"applicable": False, "reason": "CARO applies to companies only"}
    for flag, why in (("is_banking", "banking company"), ("is_insurance", "insurance company"), ("is_section8", "Section 8 company"),
                      ("is_opc", "one person company"), ("is_small_company", "small company")):
        if a.get(flag):
            return {"applicable": False, "reason": f"Excluded by paragraph 1(2): {why}"}
    kind = a.get("company_kind")
    if kind == "private" and a.get("is_subsidiary_of_public") is not True:
        if None in (paid_up_plus_reserves, borrowings, revenue):
            return {"applicable": None, "reason": "Enter paid-up capital plus reserves, borrowings and revenue to test the "
                                                  "private-company exemption"}
        if paid_up_plus_reserves <= CRORE and borrowings <= CRORE and revenue <= 10 * CRORE:
            return {"applicable": False, "reason": "Private company exemption (capital+reserves, borrowings ≤ ₹1 crore, "
                                                   "revenue ≤ ₹10 crore)"}
    if not kind:
        return {"applicable": None, "reason": "Company kind not known in PracHub"}
    return {"applicable": True, "reason": "No exclusion found"}


# ---------------- client risk (s7) ----------------
DEFAULT_FACTORS: dict[str, dict] = {
    "overdue_invoices": {"label": "Overdue invoices", "per_invoice": 10, "outstanding_bonus": 5, "outstanding_threshold": 50000,
                         "cap": 25, "sources": ["finance"]},
    "overdue_compliance": {"label": "Overdue compliance", "per_filing": 10, "cap": 25, "sources": ["roc", "gst", "tax"]},
    "missing_documents": {"label": "Missing documents", "per_request": 5, "checklist_bonus": 5, "checklist_threshold": 3,
                          "cap": 15, "sources": ["vault"]},
    "delayed_responses": {"label": "Delayed responses", "per_overdue_notice_response": 10, "per_overdue_doc_request": 5,
                          "cap": 15, "sources": ["vault"]},
    "expired_registrations": {"label": "Expired registrations", "per_expired": 10, "per_overdue_renewal": 5, "cap": 15,
                              "sources": ["roc", "gst"]},
    "credential_issues": {"label": "Credential issues", "per_issue": 10, "cap": 10, "sources": ["vault"]},
    "high_workload_low_billing": {"label": "High workload, low billing", "points": 15, "min_open_tasks": 10,
                                  "max_fy_revenue": 10000, "cap": 15, "sources": ["workos", "finance"]},
    "sla_breaches": {"label": "SLA breaches", "per_breach": 8, "cap": 15, "sources": ["support"]},
}
DEFAULT_LEVELS = {"critical": 75, "high": 50, "medium": 25}
ACTIONS = {
    "overdue_invoices": (1, "Follow up on overdue invoices and collection", "finance"),
    "overdue_compliance": (1, "Clear overdue compliance filings", "compliance"),
    "missing_documents": (2, "Request or upload missing client documents", "vault"),
    "delayed_responses": (1, "Review open notices and file pending responses", "notices"),
    "expired_registrations": (2, "Renew expired statutory registrations and certificates", "dsc"),
    "credential_issues": (2, "Update portal credentials in the vault", "vault"),
    "high_workload_low_billing": (2, "Review service scope against billing for this client", "finance"),
    "sla_breaches": (1, "Investigate SLA breaches and reassign workload", "support"),
}


def risk_level(score: int, thresholds: dict[str, int] | None = None) -> str:
    t = thresholds or DEFAULT_LEVELS
    if score >= t["critical"]:
        return "critical"
    if score >= t["high"]:
        return "high"
    if score >= t["medium"]:
        return "medium"
    return "low"


def _n(sig: dict | None, key: str) -> float:
    return float((sig or {}).get(key) or 0)


def compute_risk(signals: dict[str, dict | None], factors: dict[str, dict] | None = None,
                 thresholds: dict[str, int] | None = None) -> dict:
    """Deterministic score. `signals` maps a source name ("finance", "roc", ..., "own") to its numbers for one party,
    or None when the source could not be reached / has no endpoint (its factors are `signal_missing`, the score
    `partial`). Every point is traceable to a factor row."""
    f = factors or DEFAULT_FACTORS

    def merged(names: list[str]) -> tuple[dict, bool]:
        out: dict[str, float] = {}
        missing = False
        for n in names:
            s = signals.get(n)
            if s is None:
                missing = True
                continue
            for k, v in s.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    out[k] = out.get(k, 0) + v
        return out, missing

    own = signals.get("own") or {}
    rows = []
    for key, cfg in f.items():
        sig, missing = merged(cfg.get("sources", []))
        pts, detail, metric = 0.0, "", ""
        if key == "overdue_invoices":
            c, amt = _n(sig, "overdue_invoice_count"), _n(sig, "overdue_outstanding")
            pts = c * cfg["per_invoice"] + (cfg["outstanding_bonus"] if amt >= cfg["outstanding_threshold"] and c else 0)
            detail, metric = f"{int(c)} overdue invoice(s); {inr(amt)} outstanding", str(int(c))
        elif key == "overdue_compliance":
            c = _n(sig, "overdue_filings")
            pts, detail, metric = c * cfg["per_filing"], f"{int(c)} overdue filing(s)", str(int(c))
        elif key == "missing_documents":
            r, cl = _n(sig, "pending_doc_requests"), _n(sig, "pending_required_checklist")
            pts = r * cfg["per_request"] + (cfg["checklist_bonus"] if cl >= cfg["checklist_threshold"] else 0)
            detail, metric = f"{int(r)} pending document request(s); {int(cl)} checklist item(s) pending", str(int(r + cl))
        elif key == "delayed_responses":
            nr, dr = _n(own, "overdue_notice_responses"), _n(sig, "overdue_doc_requests")
            pts = nr * cfg["per_overdue_notice_response"] + dr * cfg["per_overdue_doc_request"]
            detail, metric = f"{int(nr)} overdue notice response(s); {int(dr)} overdue document request(s)", str(int(nr + dr))
        elif key == "expired_registrations":
            ex = _n(sig, "expired_registrations") + _n(own, "expired_dsc") + _n(own, "lapsed_ip")
            ov = _n(sig, "overdue_renewals") + _n(own, "ip_renewals_overdue")
            pts = ex * cfg["per_expired"] + ov * cfg["per_overdue_renewal"]
            detail, metric = f"{int(ex)} expired registration(s)/certificate(s); {int(ov)} overdue renewal(s)", str(int(ex + ov))
        elif key == "credential_issues":
            c = _n(sig, "credential_issues")
            pts, detail, metric = c * cfg["per_issue"], f"{int(c)} portal credential gap(s)", str(int(c))
        elif key == "high_workload_low_billing":
            tasks, rev = _n(sig, "open_tasks"), _n(sig, "fy_revenue")
            if not missing and tasks >= cfg["min_open_tasks"] and rev < cfg["max_fy_revenue"]:
                pts = cfg["points"]
            detail, metric = f"{int(tasks)} open task(s); {inr(rev)} billed this financial year", f"{int(tasks)} tasks"
        elif key == "sla_breaches":
            c = _n(sig, "sla_breaches_30d")
            pts, detail, metric = c * cfg["per_breach"], f"{int(c)} SLA breach(es) in the last 30 days", str(int(c))
        pts = int(min(cfg["cap"], max(0, round(pts))))
        if missing:
            detail = (detail + "; " if pts else "") + "signal missing: " + ", ".join(s for s in cfg["sources"] if signals.get(s) is None)
        rows.append({"factor_key": key, "label": cfg["label"], "points": pts, "max_points": cfg["cap"], "detail": detail,
                     "metric_value": metric, "signal_missing": missing})
    score = min(100, sum(r["points"] for r in rows))
    acts = sorted({ACTIONS[r["factor_key"]] for r in rows if r["points"] > 0 and r["factor_key"] in ACTIONS})
    actions = [{"priority": p, "action": a, "link_hint": h} for p, a, h in acts] or \
        [{"priority": 3, "action": "Continue routine monitoring; no elevated risk factors", "link_hint": ""}]
    return {"score": score, "risk_level": risk_level(score, thresholds), "partial": any(r["signal_missing"] for r in rows),
            "factors": rows, "actions": actions}


# ---------------- financial years ----------------
FY_RE = re.compile(r"^(\d{4})-(\d{2})$")


def fy_valid(fy: str) -> bool:
    m = FY_RE.fullmatch(fy or "")
    return bool(m) and (int(m.group(1)) + 1) % 100 == int(m.group(2))


def next_fy(fy: str) -> str:
    y = int(fy[:4]) + 1
    return f"{y}-{(y + 1) % 100:02d}"


def fy_of(d: date) -> str:
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"
