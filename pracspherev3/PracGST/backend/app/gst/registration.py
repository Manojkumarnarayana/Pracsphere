"""GST registration services and appeals as checklist jobs (gap1 P2-01). Pure: no DB, FastAPI or settings imports.

Each service says, in words a fresher can follow, what the form does, what to collect and why, and when it is due. The
steps are a checklist (repo HARD RULE 3): any order; the router locks a step only for the step's own evidence or
maker-checker. Time limits come from the rate set (`gst/rates.py`, cited, UNVERIFIED). Form names are from the CGST Rules,
2017 as the authors read them (check against cbic-gst.gov.in / the GST portal user manuals before relying on them).
Nothing here files anything: drafts are text for staff to review and file on the portal themselves.
"""
from __future__ import annotations

from datetime import date, timedelta

from .appeals import add_months, add_working_days, appeal_limitation
from .rates import (AMENDMENT_APPLY_DAYS, ASMT10_REPLY_DAYS, CANCELLATION_APPLY_DAYS, CITATIONS, FINAL_RETURN_MONTHS,
                    REGISTRATION_APPLY_DAYS, REVOCATION_APPLY_DAYS, REVOCATION_EXTENSION_DAYS, SCN_REPLY_WORKING_DAYS)

UNVERIFIED = "Time limit from the GST rate set - UNVERIFIED until a professional signs it off."

STEP_LABELS = {
    "documents_collected": "All documents collected",
    "pending_returns_filed": "Pending returns filed and tax, interest and late fee paid",
    "pre_deposit_paid": "Pre-deposit paid",
    "draft_prepared": "Application / reply drafted",
    "reviewed": "Reviewed and approved by a second person",
    "filed": "Filed on the GST portal (ARN recorded)",
    "acknowledged": "Acknowledgement received",
    "final_return_filed": "Final return (GSTR-10) filed",
    "hearing_attended": "Personal hearing attended (if one was called)",
    "order_received": "Order received and outcome recorded",
}

_PAN = ("pan", "PAN of the business", "Registration is PAN-based; the GSTIN carries the PAN.")
_PHOTO = ("photos", "Photographs of the promoters / partners / directors and the authorised signatory",
          "Uploaded in Part B of REG-01 for each person named.")
_CONST = ("constitution", "Proof of constitution (partnership deed, certificate of incorporation, trust deed...)",
          "Shows what kind of person is registering; not needed for a proprietor.")
_POB = ("place_of_business", "Proof of principal place of business (latest electricity bill / property tax receipt; rent "
        "agreement or consent letter with the owner's proof if not owned)", "The officer may verify the premises physically.")
_BANK = ("bank", "Bank account proof (cancelled cheque or first page of the passbook / statement)",
         "The bank account must be in the name of the business; refunds go there.")
_AUTH = ("authorisation", "Authorisation of the signatory (board resolution or letter of authority)",
         "The person who signs on the portal must be authorised by the business.")
_AADHAAR = ("aadhaar", "Aadhaar authentication of the promoter / authorised signatory (OTP on the registered mobile)",
            "Without Aadhaar authentication the officer must physically verify before approval (Rule 9).")
_ORDER = ("order_copy", "Copy of the order or notice", "Quote its reference number and date in the application.")

SERVICES: dict[str, dict] = {
    "new_registration": {
        "form": "REG-01", "label": "New registration",
        "what": "Apply for a GST registration (GSTIN) for a business in one state. Part A gives PAN, mobile and e-mail and "
                "creates a temporary reference number (TRN); Part B gives the business, people, places, goods / services and "
                "bank account, with documents.",
        "when": f"Within {REGISTRATION_APPLY_DAYS} days from the date the business becomes liable to register (for example the "
                "day turnover crosses the threshold, or the first inter-state taxable supply).",
        "trigger": "Date the business became liable to register",
        "limit": ("days", REGISTRATION_APPLY_DAYS, "REGISTRATION_APPLY_DAYS"), "engine_code": "GST-REG01",
        "documents": [_PAN, _CONST, _PHOTO, _POB, _BANK, _AUTH, _AADHAAR],
        "steps": ["documents_collected", "draft_prepared", "reviewed", "filed", "acknowledged", "hearing_attended",
                  "order_received"],
        "after": "The portal gives an ARN (REG-02). The officer may ask for clarification in REG-03 (reply in REG-04 within "
                 "the time given). Approval comes as REG-06 (certificate); rejection as REG-05.",
        "facts": [("liable_reason", "Why the business must register"), ("business_activity", "Main business activity"),
                  ("signatory", "Authorised signatory (name and designation)")],
    },
    "amendment_core": {
        "form": "REG-14", "label": "Amendment of core fields",
        "what": "Change a core field of the registration: legal name (without a PAN change), principal or additional place "
                "of business, or adding / removing partners, directors or the managing person. An officer must approve it.",
        "when": f"Within {AMENDMENT_APPLY_DAYS} days of the change.",
        "trigger": "Date of the change", "limit": ("days", AMENDMENT_APPLY_DAYS, "AMENDMENT_APPLY_DAYS"),
        "engine_code": "GST-REG14",
        "documents": [("change_proof", "Proof of the change (new rent agreement, resolution, partnership deed...)",
                       "The officer approves a core amendment only with evidence."), _AUTH],
        "steps": ["documents_collected", "draft_prepared", "reviewed", "filed", "order_received"],
        "after": "Approval comes as REG-15 (within 15 working days unless a REG-03 query is raised). A PAN change needs a new "
                 "registration, not an amendment.",
        "facts": [("change", "What changed"), ("change_reason", "Why it changed")],
    },
    "amendment_non_core": {
        "form": "REG-14", "label": "Amendment of non-core fields",
        "what": "Change a non-core field (for example e-mail, mobile, bank account, goods and services, trade name details). "
                "No officer approval is needed: the change takes effect when filed.",
        "when": f"Within {AMENDMENT_APPLY_DAYS} days of the change.",
        "trigger": "Date of the change", "limit": ("days", AMENDMENT_APPLY_DAYS, "AMENDMENT_APPLY_DAYS"),
        "engine_code": "GST-REG14",
        "documents": [("change_proof", "Proof of the change where one exists (bank letter, cancelled cheque...)",
                       "Keep it on file even when the portal does not ask for it.")],
        "steps": ["documents_collected", "draft_prepared", "reviewed", "filed", "acknowledged"],
        "after": "Changes of e-mail or mobile of the authorised signatory need OTP verification on the new details.",
        "facts": [("change", "What changed")],
    },
    "cancellation": {
        "form": "REG-16", "label": "Cancellation by the taxpayer",
        "what": "Ask for the registration to be cancelled: business closed, transferred, merged, constitution changed, or no "
                "longer liable. The officer cancels it by order (REG-19).",
        "when": f"Within {CANCELLATION_APPLY_DAYS} days of the event. After the order, the final return GSTR-10 is due within "
                f"{FINAL_RETURN_MONTHS} months.",
        "trigger": "Date of the event (closure, transfer, ...)", "limit": ("days", CANCELLATION_APPLY_DAYS, "CANCELLATION_APPLY_DAYS"),
        "engine_code": "GST-REG16",
        "documents": [("stock_statement", "Closing stock statement (inputs, semi-finished, finished goods, capital goods) "
                       "with the ITC in them", "ITC on closing stock must be paid back (Section 29(5)); GSTR-10 working on "
                       "the Annual and tools screen."),
                      ("closure_proof", "Proof of the event (closure resolution, transfer deed, merger order)",
                       "Supports the reason chosen in REG-16."), _AUTH],
        "steps": ["pending_returns_filed", "documents_collected", "draft_prepared", "reviewed", "filed", "order_received",
                  "final_return_filed"],
        "after": "Cancellation order REG-19; then GSTR-10 (final return). Record the order as a notice to keep its date.",
        "facts": [("reason", "Reason for cancellation"), ("stock_itc", "ITC in closing stock (Rs)")],
    },
    "scn_reply": {
        "form": "REG-18", "label": "Reply to show cause notice for cancellation",
        "what": "Answer a REG-17 notice in which the officer proposes to cancel the registration (for example returns not "
                "filed for a long time, or business not found at the address). File the missing returns first: that is "
                "usually the best reply.",
        "when": f"Within {SCN_REPLY_WORKING_DAYS} working days of the notice being served (Monday to Friday counted; public "
                "holidays are not known to PracGST - check them).",
        "trigger": "Date the REG-17 notice was served", "limit": ("working_days", SCN_REPLY_WORKING_DAYS, "SCN_REPLY_WORKING_DAYS"),
        "engine_code": "GST-REG18",
        "documents": [_ORDER, ("returns_proof", "Acknowledgements of the returns filed since the notice",
                               "Shows the default the notice talks about is cured."),
                      ("premises_proof", "Proof the business runs at the registered address (photos, utility bill)",
                       "Needed when the notice says the business was not found.")],
        "steps": ["documents_collected", "draft_prepared", "reviewed", "filed", "hearing_attended", "order_received"],
        "after": "The officer drops the proceedings (REG-20) or cancels the registration (REG-19). After REG-19, start a "
                 "revocation (REG-21) job.",
        "facts": [("grounds", "Grounds in the notice"), ("reply_points", "Main points of the reply")],
    },
    "revocation": {
        "form": "REG-21", "label": "Revocation of cancellation",
        "what": "Ask the officer to revoke a cancellation the officer made on his own (suo motu, REG-19). Before applying, "
                "file every return due up to the cancellation date and pay the tax, interest and late fee (Rule 23(1) "
                "proviso).",
        "when": f"Within {REVOCATION_APPLY_DAYS} days of the cancellation order being served. An officer may extend this by up "
                f"to {REVOCATION_EXTENSION_DAYS} days on sufficient cause; after that the route is an appeal.",
        "trigger": "Date the cancellation order (REG-19) was served", "limit": ("days", REVOCATION_APPLY_DAYS, "REVOCATION_APPLY_DAYS"),
        "extension": ("days", REVOCATION_EXTENSION_DAYS, "REVOCATION_EXTENSION_DAYS"), "engine_code": "GST-REG21",
        "documents": [_ORDER, ("returns_proof", "Acknowledgements of every return filed up to the cancellation date",
                               "The portal will not accept REG-21 while returns are pending."),
                      ("payment_proof", "Challans for tax, interest and late fee paid", "Dues must be cleared first."),
                      ("premises_proof", "Proof the business continues at the registered address",
                       "Supports the reasons for revocation.")],
        "steps": ["pending_returns_filed", "documents_collected", "draft_prepared", "reviewed", "filed", "hearing_attended",
                  "order_received"],
        "after": "The officer revokes (REG-22) or issues REG-23 asking why the application should not be rejected (reply in "
                 "REG-24, record REG-23 as a notice); rejection comes as REG-05 and can be appealed (APL-01).",
        "facts": [("order_ref", "Cancellation order reference"), ("cancel_reason", "Reason given in the order"),
                  ("reasons", "Reasons for revocation")],
    },
    "lut": {
        "form": "RFD-11", "label": "Letter of Undertaking (LUT)",
        "what": "Undertake to export (or supply to SEZ) without paying IGST. Without an LUT the business must pay IGST on "
                "exports and claim a refund.",
        "when": "Before the first zero-rated supply of the financial year; one LUT covers one financial year.",
        "trigger": "Date of the first zero-rated supply planned this year", "limit": ("days", 0, "LUT_VALIDITY"),
        "engine_code": "GST-RFD11",
        "documents": [("witnesses", "Names, addresses and occupations of two independent witnesses",
                       "RFD-11 needs two witnesses."), _AUTH,
                      ("prior_lut", "Last year's LUT acknowledgement (if any)", "Keeps the history in one file.")],
        "steps": ["documents_collected", "draft_prepared", "reviewed", "filed", "acknowledged"],
        "after": "The portal acknowledges the LUT at once (ARN). Mark export invoices 'without payment of tax' (LUT) from then.",
        "facts": [("fy", "Financial year (e.g. 2026-27)"), ("witness_1", "Witness 1"), ("witness_2", "Witness 2")],
    },
    "appeal": {
        "form": "APL-01", "label": "Appeal against an order",
        "what": "Appeal against an order (for example a demand in DRC-07, a rejection in REG-05, a refund rejection). Pay the "
                "pre-deposit first: the admitted amount in full plus a percentage of the tax still in dispute.",
        "when": "Within the appeal period from the date the order was communicated; a delay can be condoned only within the "
                "further period shown, and only on sufficient cause.",
        "trigger": "Date the order was communicated", "limit": ("appeal", 0, "APPEAL_LIMITS"), "engine_code": "GST-APL01",
        "documents": [_ORDER, ("scn_reply_copy", "Copy of the show cause notice and the reply filed",
                               "The appeal must show what was argued before the officer."),
                      ("pre_deposit_challan", "Pre-deposit payment proof (DRC-03 / payment against the demand)",
                       "The appeal is not admitted without it."),
                      ("grounds", "Statement of facts and grounds of appeal", "Drafted in the Draft card."), _AUTH],
        "steps": ["documents_collected", "pre_deposit_paid", "draft_prepared", "reviewed", "filed", "acknowledged",
                  "hearing_attended", "order_received"],
        "after": "Provisional acknowledgement APL-02 after filing (final once the certified copy of the order is given); "
                 "hearing; order APL-04. A further appeal goes to the Tribunal (APL-05).",
        "facts": [("order_ref", "Order reference"), ("level", "Appeal level: first_appeal or tribunal"),
                  ("disputed_igst", "Disputed IGST (Rs)"), ("disputed_cgst", "Disputed CGST (Rs)"),
                  ("disputed_sgst", "Disputed SGST (Rs)"), ("disputed_cess", "Disputed cess (Rs)"),
                  ("admitted_amount", "Amount admitted (Rs)"), ("penalty_only", "Penalty-only order under s.129(3) (yes/no)"),
                  ("penalty", "Penalty (Rs, penalty-only orders)"), ("grounds", "Grounds of appeal")],
    },
}

KINDS = list(SERVICES)
# Steps whose own evidence the router checks before ticking (see routers/services.py _lock)
EVIDENCE_STEPS = {"documents_collected", "pre_deposit_paid", "draft_prepared", "filed", "order_received"}


def deadline(kind: str, event_date: date | None, facts: dict | None = None) -> dict:
    """Statutory due date for the job from the cited local table. The router asks the PracHub engine first."""
    svc = SERVICES[kind]
    facts = facts or {}
    unit, n, const = svc["limit"]
    out = {"trigger": svc["trigger"], "event_date": event_date.isoformat() if event_date else None, "due_date": None,
           "extended_until": None, "condonable_until": None, "source": "local", "verified": False, "warning": UNVERIFIED,
           "citation": CITATIONS[const], "rule": svc["when"]}
    if event_date is None:
        out["warning"] = "Enter the trigger date to work out the time limit. " + UNVERIFIED
        return out
    if unit == "days":
        out["due_date"] = (event_date + timedelta(days=n)).isoformat()
    elif unit == "working_days":
        out["due_date"] = add_working_days(event_date, n).isoformat()
    elif unit == "appeal":
        lim = appeal_limitation(facts.get("level") or "first_appeal", event_date)
        out["due_date"], out["condonable_until"] = lim["due_date"], lim["condonable_until"]
    if "extension" in svc:
        _, ext, ext_const = svc["extension"]
        out["extended_until"] = (event_date + timedelta(days=n + ext)).isoformat()
        out["citation"] += " | " + CITATIONS[ext_const]
    if kind == "lut":  # file before the first zero-rated supply; valid to the end of that financial year
        fy_end = date(event_date.year + (1 if event_date.month >= 4 else 0), 3, 31)
        out["valid_until"] = fy_end.isoformat()
    if kind == "cancellation" and facts.get("order_date"):
        try:
            od = date.fromisoformat(str(facts["order_date"]))
            out["final_return_due"] = add_months(od, FINAL_RETURN_MONTHS).isoformat()
        except ValueError:
            pass
    return out


def suggested_reply_by(form: str, served_on: date | None) -> dict | None:
    """Guidance for the notice screen (never written into reply_due): REG-17 and ASMT-10 only."""
    if served_on is None:
        return None
    if form == "REG-17":
        return {"date": add_working_days(served_on, SCN_REPLY_WORKING_DAYS).isoformat(),
                "rule": f"{SCN_REPLY_WORKING_DAYS} working days from service (REG-18)", "citation": CITATIONS["SCN_REPLY_WORKING_DAYS"],
                "verified": False}
    if form == "ASMT-10":
        return {"date": (served_on + timedelta(days=ASMT10_REPLY_DAYS)).isoformat(),
                "rule": f"at most {ASMT10_REPLY_DAYS} days unless the notice gives a shorter date (ASMT-11)",
                "citation": CITATIONS["ASMT10_REPLY_DAYS"], "verified": False}
    return None


# ------------------------------------------------------------------ draft text
def _v(facts: dict, key: str, blank: str = "[to be filled]") -> str:
    v = facts.get(key)
    return str(v).strip() if v not in (None, "") else blank


def _fmt(d: date | str | None) -> str:
    if not d:
        return "[date]"
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return d.strftime("%d-%m-%Y")


def _head(tp: dict, subject: str) -> list[str]:
    return ["DRAFT - prepared in PracGST for review. Not filed. Check every statement and reference before use.", "",
            "To", "The Proper Officer", "[Jurisdiction / Range]", "",
            f"From: {tp.get('legal_name') or '[legal name]'}" + (f" (trade name {tp['trade_name']})" if tp.get("trade_name") else ""),
            f"GSTIN: {tp.get('gstin') or '[GSTIN]'}", "", f"Subject: {subject}", "", "Sir / Madam,", ""]


def _foot(tp: dict, documents: list[str]) -> list[str]:
    lines = [""]
    if documents:
        lines += ["Documents enclosed:"] + [f"{i}. {d}" for i, d in enumerate(documents, 1)] + [""]
    lines += ["We request you to consider the above and pass an appropriate order. We also request an opportunity of "
              "personal hearing before any adverse decision.", "", "Yours faithfully,",
              f"For {tp.get('legal_name') or '[legal name]'}", "", "[Authorised signatory]", "[Designation]",
              "Place: [place]   Date: [date]", "",
              "Statutory references in this draft come from PracGST's unverified rate set; confirm them before filing."]
    return lines


def draft_text(kind: str, tp: dict, facts: dict | None, event_date: date | None, notice: dict | None = None,
               documents: list[str] | None = None) -> str:
    """Plain-text draft of the application or reply for a job. Missing inputs stay as [to be filled]."""
    svc = SERVICES[kind]
    f = facts or {}
    n = notice or {}
    ref = n.get("reference_no") or _v(f, "order_ref", "[reference]")
    on = n.get("issue_date") or n.get("order_date") or event_date
    body: list[str]
    if kind == "revocation":
        subject = f"Application for revocation of cancellation of registration (FORM GST REG-21) - order {ref} dated {_fmt(on)}"
        body = [f"1. Our registration was cancelled by your order {ref} dated {_fmt(on)} (FORM GST REG-19), served on "
                f"{_fmt(event_date)}. The reason given was: {_v(f, 'cancel_reason')}.",
                "2. We have since filed every return due up to the date of cancellation and paid the tax, interest and late "
                "fee due, as required by the proviso to Rule 23(1) of the CGST Rules, 2017 (acknowledgements enclosed).",
                f"3. Reasons for revocation: {_v(f, 'reasons')}.",
                "4. The business continues to operate at the registered place of business, and we undertake to comply with "
                "every requirement of the Act from now on.",
                f"5. This application is made within the time allowed by Section 30(1) of the CGST Act, 2017."]
    elif kind == "scn_reply":
        subject = f"Reply to show cause notice {ref} dated {_fmt(on)} (FORM GST REG-17) - FORM GST REG-18"
        body = [f"1. We refer to the notice {ref} dated {_fmt(on)}, served on {_fmt(event_date)}, proposing cancellation of "
                f"our registration on the ground: {_v(f, 'grounds')}.",
                f"2. Our reply: {_v(f, 'reply_points')}.",
                "3. All returns due up to today have been filed (acknowledgements enclosed). The business is carried on at "
                "the registered place of business.",
                "4. We therefore request that the proceedings be dropped (FORM GST REG-20)."]
    elif kind == "appeal":
        level = f.get("level") or "first_appeal"
        subject = (f"Appeal against order {ref} dated {_fmt(on)} - FORM GST APL-01" if level == "first_appeal"
                   else f"Appeal to the Appellate Tribunal against order {ref} dated {_fmt(on)} - FORM GST APL-05")
        body = [f"1. The order {ref} dated {_fmt(on)} was communicated to us on {_fmt(event_date)}.",
                "2. Statement of facts: [facts of the case].",
                f"3. Grounds of appeal: {_v(f, 'grounds')}.",
                f"4. Amount admitted: Rs {_v(f, 'admitted_amount', '0')}. The pre-deposit required has been paid (challan "
                "enclosed).",
                "5. Relief sought: set aside the order to the extent appealed against, with consequential relief."]
    elif kind == "cancellation":
        subject = "Application for cancellation of registration - FORM GST REG-16"
        body = [f"1. We request cancellation of our registration with effect from {_fmt(event_date)}.",
                f"2. Reason: {_v(f, 'reason')}.",
                f"3. ITC contained in closing stock: Rs {_v(f, 'stock_itc', '[amount]')}, which will be paid as required by "
                "Section 29(5) (details in the stock statement enclosed).",
                "4. All returns up to the date of the application have been filed. We will file the final return in FORM "
                "GSTR-10."]
    elif kind == "lut":
        subject = f"Letter of Undertaking for export without payment of IGST - FORM GST RFD-11 - FY {_v(f, 'fy')}"
        body = [f"1. We undertake, for the financial year {_v(f, 'fy')}, to export goods or services (or supply to SEZ) "
                "without payment of integrated tax, under Rule 96A of the CGST Rules, 2017.",
                "2. We undertake to pay the tax due with interest if the goods are not exported, or payment for services "
                "is not received, within the time allowed.",
                f"3. Witnesses: (1) {_v(f, 'witness_1')}; (2) {_v(f, 'witness_2')}."]
    elif kind in ("amendment_core", "amendment_non_core"):
        subject = f"Application for amendment of registration ({'core' if kind == 'amendment_core' else 'non-core'} fields) - FORM GST REG-14"
        body = [f"1. The following particulars changed on {_fmt(event_date)}: {_v(f, 'change')}.",
                f"2. Reason: {_v(f, 'change_reason', '[reason]')}.",
                "3. We request that the registration be amended accordingly."]
    else:  # new_registration: a data sheet for Part A / Part B of REG-01
        subject = "Application for new registration - FORM GST REG-01 (data sheet for the portal)"
        body = [f"1. Liable to register from {_fmt(event_date)} because: {_v(f, 'liable_reason')}.",
                f"2. Main business activity: {_v(f, 'business_activity')}.",
                f"3. Authorised signatory: {_v(f, 'signatory')}.",
                "4. Principal place of business, additional places, goods / services (HSN / SAC) and bank account: "
                "[from the documents collected].",
                "5. Aadhaar authentication: [opted / not opted]."]
    docs = documents if documents is not None else [d[1] for d in svc["documents"]]
    return "\n".join(_head(tp, subject) + body + _foot(tp, docs))


def notice_reply_text(notice: dict, tp: dict, grounds: list[str] | None = None, facts: str = "") -> str:
    """Plain-text reply to a GST notice, for staff to edit and send through PracDraftDesk."""
    form = notice.get("form") or "OTHER"
    ref = notice.get("reference_no") or "[reference]"
    subject = f"Reply to {form} notice {ref} dated {_fmt(notice.get('issue_date'))}" + (
        f" for {notice['period']}" if notice.get("period") else "")
    paras = [f"We refer to the above notice ({notice.get('form_label') or form}), received on "
             f"{_fmt(notice.get('received_date'))}" + (f", which states: {notice['subject']}" if notice.get("subject") else "") + "."]
    if notice.get("demand_amount") not in (None, "", 0, "0", "0.00"):
        paras.append(f"The notice proposes a demand of Rs {notice['demand_amount']}.")
    paras.append(f"Facts: {facts.strip() or '[facts of the case]'}")
    pts = [g.strip() for g in (grounds or []) if g and g.strip()] or ["[ground 1]", "[ground 2]"]
    paras.append("Our submissions:\n" + "\n".join(f"   ({chr(97 + i)}) {g}" for i, g in enumerate(pts[:26])))
    paras.append("In view of the above, we request that the proceedings be dropped.")
    lines = _head(tp, subject) + [f"{i}. {p}" for i, p in enumerate(paras, 1)]
    return "\n".join(lines + _foot(tp, []))
