"""PracIBC work types. Each one is a checklist (HARD RULE 3): steps in any order; the only locks are evidence (`document` = a PracVault
document id, `reference` = a reference number) and maker-checker (`after_review` steps open after a reviewer other than the preparer
approves the `review` step). `hint` is guidance only ("usually ..."), never enforced. Dates in hints are unverified (spec 05).

Nothing here is filed with IBBI, the NCLT or any portal by PracIBC: a person files and records the reference (decision D-I14). The NCLT
application itself is run in praclegal.
"""
from __future__ import annotations

R = {"key": "review", "title": "Review by a second person", "evidence": "review", "hint": "Maker-checker: not the preparer"}

TEMPLATES: dict[str, dict] = {
    "cirp_admission": {
        "label": "CIRP: admission to CoC constitution", "group": "cirp", "subject_type": "engagement", "fields": [],
        "steps": [
            {"key": "order", "title": "Admission order saved in PracVault", "evidence": "document"},
            {"key": "announcement", "title": "Public announcement published", "evidence": "reference",
             "hint": "Reg 6: within 3 days of appointment (unverified). Reference = newspaper and date"},
            {"key": "management", "title": "Management and records of the corporate debtor taken over", "hint": "s.18, s.25"},
            {"key": "bank", "title": "Bank accounts and authorised signatories updated"},
            {"key": "claims", "title": "Claims collated and verified", "hint": "Claims tab; list of creditors, Reg 13"},
            {"key": "ar", "title": "Authorised representative applied for, where a class exists", "hint": "Reg 16A; N/A when there is no class"},
            R,
            {"key": "coc_report", "title": "Report certifying the CoC filed with the AA", "evidence": "reference", "after_review": True,
             "hint": "Reg 17(1). Reference = filing number; the application runs in praclegal"},
            {"key": "cp1", "title": "Form CP-1 filed with IBBI", "evidence": "reference", "after_review": True,
             "hint": "Reg 40B: by the 10th of the month after the CoC report (unverified)"},
        ],
    },
    "resolution_process": {
        "label": "CIRP: resolution plan process", "group": "cirp", "subject_type": "engagement", "fields": [],
        "steps": [
            {"key": "valuers", "title": "Registered valuers appointed", "hint": "Reg 27; usually by day 47 (unverified)"},
            {"key": "valuation", "title": "Fair value and liquidation value received", "evidence": "document", "hint": "Reg 35: confidential"},
            {"key": "form_g", "title": "Invitation for EoI published (Form G)", "evidence": "reference", "hint": "Reg 36A; usually by day 60 (unverified)"},
            {"key": "im", "title": "Information memorandum given to the CoC", "evidence": "document", "hint": "Reg 36; day 95 (unverified)"},
            {"key": "lists", "title": "Provisional and final lists of applicants issued", "hint": "Plans tab; s.29A checks recorded per applicant"},
            {"key": "rfrp", "title": "RFRP and evaluation matrix issued", "evidence": "document", "hint": "Reg 36B"},
            {"key": "avoidance", "title": "Preferential and other transactions reviewed", "hint": "Reg 35A: days 75, 115, 130 (unverified)"},
            {"key": "evaluation", "title": "Plans evaluated and put to the CoC", "hint": "Vote recorded on the meeting; 66% (s.30(4))"},
            R,
            {"key": "form_h", "title": "Plan and compliance certificate (Form H) filed with the AA", "evidence": "reference", "after_review": True,
             "hint": "s.30(6), Reg 39(4). The application runs in praclegal"},
            {"key": "order", "title": "AA order saved in PracVault", "evidence": "document", "after_review": True},
        ],
    },
    "cirp_filings": {
        "label": "CIRP: IBBI and NCLT filings", "group": "filings", "subject_type": "engagement", "fields": [],
        "steps": [
            {"key": "prep", "title": "Filing pack prepared", "hint": "Timeline tab shows what is due"},
            R,
            {"key": "cp2", "title": "Form CP-2 filed (CoC to RFRP)", "evidence": "reference", "after_review": True,
             "hint": "Reg 40B: by the 10th of the month after the RFRP (unverified)"},
            {"key": "cp3a", "title": "Form CP-3A filed (application to the AA)", "evidence": "reference", "after_review": True,
             "hint": "Reg 40B: by the 10th of the month after filing (unverified)"},
            {"key": "cp3b", "title": "Form CP-3B filed (AA order)", "evidence": "reference", "after_review": True,
             "hint": "Reg 40B: within 7 days of disposal (unverified)"},
            {"key": "cp4", "title": "Form CP-4 filed (avoidance transactions)", "evidence": "reference", "after_review": True,
             "hint": "N/A when none were reported"},
            {"key": "cp5", "title": "Form CP-5 filed for each month so far", "evidence": "reference", "after_review": True,
             "hint": "Reg 40B: by the 10th of every month (unverified). Reference = last month filed"},
            {"key": "extension", "title": "Extension application filed, if needed", "evidence": "reference", "after_review": True,
             "hint": "s.12(2): 66% CoC vote. N/A when not needed"},
        ],
    },
    "coc_meeting": {
        "label": "CoC meeting", "group": "meetings", "subject_type": "meeting", "fields": [],
        "steps": [
            {"key": "agenda", "title": "Agenda settled"},
            {"key": "notice_draft", "title": "Notice drafted in PracDraftDesk", "evidence": "reference", "hint": "Reference = draft number"},
            {"key": "notice_sent", "title": "Notice served on every participant", "evidence": "reference",
             "hint": "Reg 19: 5 days, or shorter by CoC decision, not less than 24 hours (unverified)"},
            {"key": "held", "title": "Meeting held and attendance recorded"},
            {"key": "votes", "title": "Votes recorded", "hint": "Reg 25: voting window at least 24 hours (unverified)"},
            {"key": "minutes_draft", "title": "Minutes drafted in PracDraftDesk", "evidence": "reference"},
            R,
            {"key": "minutes_sent", "title": "Minutes circulated to participants", "evidence": "reference", "after_review": True,
             "hint": "Reg 24(7): within 48 hours (unverified)"},
            {"key": "minutes_saved", "title": "Signed minutes saved in PracVault", "evidence": "document", "after_review": True},
        ],
    },
    "liquidation_filings": {
        "label": "Liquidation: filings and dissolution", "group": "filings", "subject_type": "engagement", "fields": [],
        "steps": [
            {"key": "order", "title": "Liquidation order saved in PracVault", "evidence": "document"},
            {"key": "announcement", "title": "Public announcement published", "evidence": "reference", "hint": "Reg 12: within 5 days (unverified)"},
            {"key": "records", "title": "CIRP records received from the resolution professional", "hint": "s.34(5)"},
            {"key": "security", "title": "Secured creditors' decisions recorded", "hint": "Claims tab; s.52(2), Reg 21A: 14 days (unverified)"},
            {"key": "prelim", "title": "Preliminary report given to the committee", "evidence": "document", "hint": "Reg 13: 30 days (unverified)"},
            {"key": "sale", "title": "Assets sold or dealt with", "hint": "Estate tab; committee approval as the regulations require"},
            R,
            {"key": "list", "title": "List of stakeholders filed with the AA", "evidence": "reference", "after_review": True,
             "hint": "Reg 31(2): 30 days from the last date for claims (unverified)"},
            {"key": "progress", "title": "Progress reports filed for each quarter", "evidence": "reference", "after_review": True,
             "hint": "Reg 15: 15 days after the quarter. Reference = last quarter filed"},
            {"key": "distribution", "title": "Distribution made and recorded", "evidence": "reference", "after_review": True,
             "hint": "Reg 42(2): 15 days from receipt (unverified). An approved run on the Distribution tab comes first in practice"},
            {"key": "dissolution", "title": "Dissolution application filed", "evidence": "reference", "after_review": True,
             "hint": "s.54(1): within 180 days. The application runs in praclegal"},
            {"key": "order_dissolved", "title": "Dissolution order saved and engagement closed", "evidence": "document", "after_review": True},
        ],
    },
    "voluntary_filings": {
        "label": "Voluntary liquidation: filings", "group": "filings", "subject_type": "engagement", "fields": [],
        "steps": [
            {"key": "declaration", "title": "Declaration of solvency and special resolution saved", "evidence": "document", "hint": "s.59(3), Reg 3"},
            {"key": "creditors", "title": "Creditors' approval recorded", "hint": "Two-thirds in value within 7 days; N/A when no debt"},
            {"key": "inform", "title": "RoC and IBBI informed", "evidence": "reference", "hint": "s.59(4): within 7 days (unverified)"},
            {"key": "announcement", "title": "Public announcement published", "evidence": "reference", "hint": "Reg 14: within 5 days (unverified)"},
            {"key": "prelim", "title": "Preliminary report given to the corporate person", "evidence": "document", "hint": "Reg 9: 45 days (unverified)"},
            {"key": "claims", "title": "Claims verified and list of stakeholders prepared", "hint": "Claims tab"},
            R,
            {"key": "distribution", "title": "Distribution made and recorded", "evidence": "reference", "after_review": True,
             "hint": "Reg 35: 30 days from receipt (unverified)"},
            {"key": "final", "title": "Final report sent to IBBI and the RoC", "evidence": "reference", "after_review": True, "hint": "Reg 38"},
            {"key": "dissolution", "title": "Dissolution application filed with the AA", "evidence": "reference", "after_review": True,
             "hint": "s.59(7). The application runs in praclegal"},
        ],
    },
}
