"""Idempotent demo-data loader: fills one organization with mock-like sample data.

The mocks in ``mockscreens/`` (Home, My Work, Inbox, Calendar, Today, All Workspaces and the Office
tabs) assume an Indian practice-management firm with clients such as Brigade Babycare and Nivah Foods,
GST / ROC / TDS / FSSAI work and a team (Sai Kumar, Anitha Reddy, Ravi Teja, Priya Sharma, Deepak
Verma, Mohan).  This script creates that data in one organization so the screens have content.

Usage (from ``backend/``; PowerShell: ``$env:PYTHONPATH='.'``)::

    PYTHONPATH=. .venv/Scripts/python scripts/seed_demo_data.py --org-slug <slug> [--user-email me@x.com]
    PYTHONPATH=. .venv/Scripts/python scripts/seed_demo_data.py --org-id <uuid> --dry-run
    PYTHONPATH=. .venv/Scripts/python scripts/seed_demo_data.py --org-name "Sai Kumar" --purge

How rows are marked: every row this script inserts gets a deterministic id,
``uuid5(NAMESPACE, "<org id>|<kind>|<key>")``, so a re-run finds and skips it and ``--purge``
recomputes the same ids and deletes exactly those rows.  Rows written by the app's own hooks while
seeding (task / job activity, approval events) hang off seeded rows with ON DELETE CASCADE.  Demo
team members are users with emails on ``demo-seed.example.com``; workspaces the script creates get a
``*-demo-seed`` slug.  Nothing is written to ``security_audit_events``: that table is append-only
(trigger) and could never be purged.

Corrections: a re-run skips existing ids, so fixes to rows an older version wrote are ``Plan.fixups``
(async callables run after the inserts, e.g. prj_projects status ACTIVE -> a real project status, monthly
expense copies no longer RECURRING).  ``Plan.late`` models (service-ticket children) are inserted after
``mirror_service_tickets``.  With ``--areas`` the areas still run in ``AREAS`` order.  Purge also removes
the rows app hooks write about seeded records without a foreign key (notifications, stars, ``scs_activity``,
``personal_activity_events``); org-level number counters (``jobs_code_sequences``, ``approvals_counters``,
``scs_number_counters``) stay.  Rows that only fixups insert (shared-workspace tasks / projects, favourites) have
their ids reserved in the plan (``Plan.reserve``), so purge deletes them too.

Dates are relative to "today" in ``--tz`` (default Asia/Kolkata), so Today / This week / Overdue all
have content.  A re-run never moves dates of rows that already exist; run ``--purge`` then seed again
to re-date everything.

Domain code paths used: identity ``create_workspace`` / ``add_member`` (workspace + owner/member
roles), All Workspaces profile + ``workspace.created`` event + Settings profile sync, Jobs numbering
(``next_job_reference``), Approvals numbering (``next_request_number``), Service-ticket numbering
(``allocate_number`` + ``log_activity``), Office ``numbered`` codes (timesheets, communications) and
office_core ``reference_code``.  The tasks / jobs / approvals ``before_flush`` listeners are active
(``app.main`` is imported), so task and job timelines get their "created" activity rows.  Plain ORM
inserts are used where the services offer nothing beyond an insert (office_core create_* only add a
random code and an assignment notification) or cannot take explicit ids / back-dated timestamps.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo

BACKEND_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
for _path in (BACKEND_DIR, SCRIPTS_DIR):  # scripts/ holds the demo_seed_areas package
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from demo_seed_areas import Lazy  # noqa: E402 - one class shared with the area modules

SEED_TAG = "demo-seed"
NAMESPACE = UUID("7f1d5c0e-3c2b-5b7a-9e64-0d3e5eed0001")
DEMO_EMAIL_DOMAIN = "demo-seed.example.com"
WORKSPACE_SLUG_SUFFIX = "-demo-seed"

# (workspace_type, name, description, demo members besides the owner)
WORKSPACES: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("OFFICE", "Office", "Company operations, internal work and team collaboration.", ()),
    ("PERSONAL", "Personal", "Personal tasks, goals and everyday life management.", ("priya", "anitha")),
    ("HEALTH_MEDICAL", "Health & Medical", "Health tracking, appointments, reports and wellness.", ("mohan",)),
    ("FINANCE", "Finance", "Income, expenses, investments and financial planning.", ("anitha", "deepak")),
    ("BANKING", "Banking", "Bank accounts, loans, cards and related tasks.", ("ravi",)),
    ("LEGAL_COMPLIANCE", "Legal & Compliance", "Legal matters, compliance, filings and regulatory work.", ("priya", "ravi", "anitha")),
    ("FAMILY", "Family", "Family related tasks, events and important information.", ("deepak", "mohan")),
    ("ASSETS_PROPERTY", "Assets & Property", "Properties, vehicles, assets and maintenance.", ("deepak", "ravi")),
    ("LEARNING", "Learning", "Courses, certifications and learning goals.", ("priya",)),
    ("TRAVEL", "Travel", "Trips, itineraries, bookings and travel plans.", ("mohan",)),
]

# (key = lower-case first name, display name)
DEMO_PEOPLE: list[tuple[str, str]] = [
    ("sai", "Sai Kumar"),
    ("anitha", "Anitha Reddy"),
    ("ravi", "Ravi Teja"),
    ("priya", "Priya Sharma"),
    ("deepak", "Deepak Verma"),
    ("mohan", "Mohan Rao"),
]


# ============================================================================ helpers
def did(org_id: UUID, *parts: str) -> UUID:
    """Deterministic id of one seeded row (the purge marker)."""
    return uuid5(NAMESPACE, f"{org_id}|" + "|".join(parts))


def _h(text: str) -> float:
    return int(hashlib.sha1(text.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF


@dataclass
class Ctx:
    org_id: UUID
    org_name: str
    actor_id: UUID
    me_id: UUID
    focus: bool
    tz: ZoneInfo
    today: date
    now: datetime
    people: dict[str, UUID] = field(default_factory=dict)  # first-name key -> user id
    names: dict[UUID, str] = field(default_factory=dict)
    pool: list[UUID] = field(default_factory=list)  # Office assignees
    ws: dict[str, UUID] = field(default_factory=dict)  # workspace_type -> id

    def id(self, *parts: str) -> UUID:
        return did(self.org_id, *parts)

    def at(self, days: int, hhmm: str = "10:00") -> datetime:
        hh, mm = (int(x) for x in hhmm.split(":"))
        local = datetime.combine(self.today + timedelta(days=days), time(hh, mm), tzinfo=self.tz)
        return local.astimezone(UTC)

    def ago(self, minutes: int) -> datetime:
        return self.now - timedelta(minutes=minutes)

    def day(self, days: int) -> date:
        return self.today + timedelta(days=days)

    def who(self, hint: str | None, salt: str, me_share: float = 0.25) -> UUID:
        """Assignee: ``me`` / a first-name key / None (spread by hash)."""
        if hint == "me":
            return self.me_id if self.focus else self._spread(salt)
        if hint and hint in self.people:
            return self.people[hint]
        if self.focus and _h(salt) < me_share:
            return self.me_id
        return self._spread(salt)

    def _spread(self, salt: str) -> UUID:
        pool = [p for p in self.pool if not self.focus or p != self.me_id] or self.pool or [self.me_id]
        return pool[int(_h(salt + "#") * 1_000_003) % len(pool)]

    def stamp(self, created: datetime, updated: datetime | None = None) -> dict[str, Any]:
        updated = updated or created
        return {"created_at": created, "updated_at": max(created, updated)}

    def name(self, user_id: UUID | None) -> str:
        return self.names.get(user_id, "Someone") if user_id else "System"

    def month(self, offset: int = 0) -> str:
        first = self.today.replace(day=1)
        y, m = first.year, first.month + offset
        while m < 1:
            y, m = y - 1, m + 12
        while m > 12:
            y, m = y + 1, m - 12
        return date(y, m, 1).strftime("%b %Y")


@dataclass
class Plan:
    """Rows to insert, grouped by model in dependency order."""

    groups: list[tuple[type, list[tuple[UUID, dict[str, Any]]]]] = field(default_factory=list)
    _index: dict[type, int] = field(default_factory=dict)
    sequential: set[type] = field(default_factory=set)  # flush after each row (count/max based numbering)

    def add(self, model: type, row_id: UUID, **values: Any) -> UUID:
        if model not in self._index:
            self._index[model] = len(self.groups)
            self.groups.append((model, []))
        self.groups[self._index[model]][1].append((row_id, values))
        return row_id

    reserved: dict[type, set[UUID]] = field(default_factory=dict)  # ids purge must also try (rows skipped this run)
    # corrections of rows an older seed version wrote (a re-run skips existing ids): async fn(session, dry, report)
    fixups: list[Any] = field(default_factory=list)
    # models inserted after mirror_service_tickets (rows that reference the mirrored svc_tickets)
    late: set[type] = field(default_factory=set)
    # async fn(session_factory, report) run after the seed transaction commits (services with their own transactions)
    after: list[Any] = field(default_factory=list)
    # async fn(session_factory, report) run by --purge before it deletes the planned rows
    before_purge: list[Any] = field(default_factory=list)

    def reserve(self, model: type, row_id: UUID) -> None:
        self.reserved.setdefault(model, set()).add(row_id)

    def ids(self) -> set[UUID]:
        return {rid for _m, rows in self.groups for rid, _v in rows} | {i for ids in self.reserved.values() for i in ids}


# ============================================================================ data
CLIENTS = [
    # key, name, company, contact, email, phone, status, notes
    ("brigade", "Brigade Babycare", "Brigade Babycare (OPC) Pvt Ltd", "Rahul Mehta", "rahul@brigadebabycare.example.com", "+91 98450 11223", "ACTIVE", "GST revocation, monthly GST and ROC compliance."),
    ("nivah", "Nivah Foods", "Nivah Foods Pvt Ltd", "Kiran Rao", "accounts@nivahfoods.example.com", "+91 99001 22334", "ACTIVE", "FSSAI licence, GST returns and payroll."),
    ("trident", "Trident Labs", "Trident Labs LLP", "Suresh Iyer", "finance@tridentlabs.example.com", "+91 98860 44556", "ACTIVE", "Annual ROC filings and DIR-3 KYC."),
    ("blueleaf", "BlueLeaf Pvt Ltd", "BlueLeaf Private Limited", "Neha Kapoor", "neha@blueleaf.example.com", "+91 90080 33445", "ACTIVE", "Bank KYC refresh and statutory registers."),
    ("abc", "ABC Traders", "ABC Traders", "Arjun Reddy", "arjun@abctraders.example.com", "+91 97400 55667", "ACTIVE", "New client: onboarding, GST and accounting setup."),
    ("pracsphere", "Pracsphere", "Pracsphere Technologies Pvt Ltd", "Vikram Shetty", "ops@pracsphere.example.com", "+91 80 4567 8900", "ACTIVE", "Website development and advisory retainer."),
    ("kavya", "Kavya Exports", "Kavya Exports Pvt Ltd", "Kavya Nair", "kavya@kavyaexports.example.com", "+91 98440 66778", "ACTIVE", "Exports: LUT, TDS and trademark matters."),
    ("mehta", "Mehta & Co", "Mehta & Co", "Hitesh Mehta", "hitesh@mehtaco.example.com", "+91 99860 77889", "ACTIVE", "TDS returns and quarterly reviews."),
    ("desai", "Desai Holdings", "Desai Holdings Pvt Ltd", "Anil Desai", "anil@desaiholdings.example.com", "+91 98200 88990", "ACTIVE", "Secretarial work and audit readiness."),
    ("vedika", "Vedika Retail", "Vedika Retail LLP", "Meera Joshi", "meera@vedikaretail.example.com", "+91 97310 99001", "ACTIVE", "GST amendments and labour registrations."),
    ("starline", "Starline Ventures", "Starline Ventures Pvt Ltd", "Rohan Gupta", "rohan@starline.example.com", "+91 99450 10112", "ACTIVE", "Payroll processing and professional tax."),
    ("pixelsoft", "PixelSoft Technologies", "PixelSoft Technologies Pvt Ltd", "Sneha Pillai", "accounts@pixelsoft.example.com", "+91 98800 21223", "ACTIVE", "Bank reconciliation and ROC returns."),
    ("apex", "Apex Innovations", "Apex Innovations Pvt Ltd", "Karthik Menon", "karthik@apexinnovations.example.com", "+91 90360 32334", "ACTIVE", "New company incorporation."),
    ("megha", "Megha & Co", "Megha & Co", "Megha Kulkarni", "megha@meghaco.example.com", "+91 99160 43445", "INACTIVE", "Engagement paused after board meeting follow-up."),
    ("greenvalley", "Green Valley Organics", "Green Valley Organics LLP", "Prakash Gowda", "prakash@greenvalley.example.com", "+91 94480 54556", "ARCHIVED", "Engagement closed in FY 2025-26."),
]
ACTIVE_CLIENTS = [c[0] for c in CLIENTS if c[6] == "ACTIVE"]

PROJECTS = [
    # key, name, client, owner, status, start offset, end offset, description
    ("gst_revocation", "GST Revocation", "brigade", "me", "ACTIVE", -20, 8, "Revocation of the cancelled GST registration and filing of pending returns."),
    ("fssai_renewal", "FSSAI Licence Renewal", "nivah", "me", "ACTIVE", -12, 12, "Renewal of the state FSSAI licence including site verification."),
    ("website", "Website Development", "pracsphere", "priya", "ACTIVE", -30, 25, "New marketing website: content, design approvals and launch."),
    ("prac2fa", "Prac2FA", None, "me", "ACTIVE", -45, 20, "Internal project: two-factor sign-in rollout for the client portal."),
    ("onboarding_abc", "Client Onboarding", "abc", "anitha", "ACTIVE", -5, 15, "Onboard ABC Traders: KYC, engagement letter, GST and books setup."),
    ("annual_compliance", "Annual Compliance 2026", "trident", "priya", "ACTIVE", -25, 30, "AOC-4, MGT-7, DIR-3 KYC and board meetings for FY 2025-26."),
    ("tds_prep", "TDS Return Preparation", "mehta", "priya", "ACTIVE", -10, 10, "Quarterly TDS returns (24Q / 26Q) and Form 16A issuance."),
    ("payroll_setup", "Payroll Setup", "starline", "deepak", "PLANNED", 3, 40, "Payroll structure, PF/ESI and professional tax registration."),
    ("trademark", "Trademark Registration", "kavya", "anitha", "ACTIVE", -40, 18, "Class 29 and 30 trademark applications and objection replies."),
    ("incorporation", "Company Incorporation", "apex", "ravi", "ACTIVE", -8, 22, "Name reservation, SPICe+ filing and post-incorporation compliance."),
    ("kyc_refresh", "Bank KYC Refresh", "blueleaf", "ravi", "ON_HOLD", -15, 5, "Periodic KYC refresh with the bank; waiting for board resolution."),
    ("audit_ready", "Audit Readiness FY 2025-26", "desai", "mohan", "PLANNED", 5, 60, "Fixed asset register, ledger scrutiny and audit schedules."),
    ("esi_pf_reg", "ESI & PF Registration", "vedika", "deepak", "COMPLETED", -60, -12, "Employer registration under ESI and EPF."),
    ("roc_return_fy25", "ROC Annual Return FY 2024-25", "pixelsoft", "mohan", "COMPLETED", -75, -20, "Annual return and financial statements filing."),
]

TICKETS = [
    # key, title, client, project, status, priority, assignee, due days, due time, created days ago
    ("t01", "GST Revocation - reply to show cause notice", "brigade", "gst_revocation", "IN_PROGRESS", "HIGH", "anitha", 2, "17:00", 6),
    ("t02", "Name Reservation (RUN) for new company", "apex", "incorporation", "IN_PROGRESS", "NORMAL", "ravi", 3, "12:00", 4),
    ("t03", "Monthly GST Filing - {pm}", "brigade", None, "NEW", "HIGH", "anitha", 8, "18:00", 1),
    ("t04", "Client Call - Project Discussion", "pracsphere", "website", "TRIAGED", "NORMAL", "me", 0, "16:00", 2),
    ("t05", "Directors Meeting Follow-up", "desai", None, "NEW", "LOW", "mohan", 11, "11:00", 3),
    ("t06", "GST Amendment - additional place of business", "vedika", None, "TRIAGED", "LOW", "priya", 28, "15:00", 2),
    ("t07", "TDS Payment (Q2) challan mismatch", "kavya", None, "WAITING", "HIGH", "me", -1, "17:00", 9),
    ("t08", "FSSAI site verification scheduling", "nivah", "fssai_renewal", "WAITING", "NORMAL", "me", 4, "12:00", 5),
    ("t09", "PAN correction request", "blueleaf", None, "NEW", "NORMAL", "ravi", 6, "14:00", 1),
    ("t10", "DSC renewal for directors", "trident", "annual_compliance", "IN_PROGRESS", "NORMAL", "priya", -2, "16:00", 10),
    ("t11", "Notice reply - GSTR-3B vs GSTR-2B mismatch", "nivah", None, "IN_PROGRESS", "URGENT", "me", 1, "13:00", 4),
    ("t12", "Professional tax registration", "starline", "payroll_setup", "NEW", "NORMAL", "deepak", 9, "11:00", 2),
    ("t13", "LUT filing for exports FY 2026-27", "kavya", None, "RESOLVED", "NORMAL", "anitha", -5, "12:00", 15),
    ("t14", "E-way bill portal access issue", "abc", None, "IN_PROGRESS", "HIGH", "ravi", -3, "11:00", 7),
    ("t15", "Form 16 issuance for employees", "starline", None, "WAITING", "LOW", "deepak", 12, "17:00", 6),
    ("t16", "MGT-7 annual return query", "pixelsoft", None, "CLOSED", "NORMAL", "mohan", -15, "12:00", 25),
    ("t17", "DIR-3 KYC for directors", "trident", "annual_compliance", "TRIAGED", "NORMAL", "priya", 5, "12:00", 3),
    ("t18", "Change of registered office", "desai", None, "IN_PROGRESS", "NORMAL", "mohan", 7, "15:00", 8),
    ("t19", "Board resolution draft for bank account", "blueleaf", "kyc_refresh", "WAITING", "NORMAL", "me", 3, "11:00", 5),
    ("t20", "Share allotment - PAS-3 filing", "apex", "incorporation", "NEW", "HIGH", "ravi", 10, "12:00", 1),
    ("t21", "Trademark objection reply", "kavya", "trademark", "IN_PROGRESS", "HIGH", "anitha", 4, "17:00", 12),
    ("t22", "Shop & Establishment licence renewal", "vedika", None, "NEW", "LOW", "deepak", 20, "11:00", 2),
    ("t23", "Payroll query - salary revision", "starline", None, "TRIAGED", "NORMAL", "deepak", 2, "15:00", 1),
    ("t24", "Accounting software access request", "abc", "onboarding_abc", "IN_PROGRESS", "LOW", "anitha", 1, "12:00", 3),
    ("t25", "Vendor payment reconciliation", "pixelsoft", None, "WAITING", "NORMAL", "ravi", -4, "17:00", 11),
    ("t26", "Bank statement request - {pm2} & {pm}", "blueleaf", "kyc_refresh", "NEW", "LOW", "ravi", 5, "16:00", 2),
    ("t27", "ITR filing - Individuals (directors)", "nivah", None, "IN_PROGRESS", "NORMAL", "priya", 17, "12:00", 6),
    ("t28", "Audit query response - fixed assets", "desai", "audit_ready", "NEW", "NORMAL", "mohan", 14, "15:00", 1),
    ("t29", "MSME (Udyam) registration update", "abc", "onboarding_abc", "RESOLVED", "LOW", "anitha", -8, "12:00", 14),
    ("t30", "Website content approval", "pracsphere", "website", "IN_PROGRESS", "NORMAL", "priya", 6, "11:00", 4),
    ("t31", "Import Export Code update", "kavya", None, "CLOSED", "LOW", "anitha", -20, "12:00", 30),
    ("t32", "GST registration - new branch", "brigade", "gst_revocation", "CANCELLED", "LOW", "me", -10, "12:00", 18),
]

# category -> work steps (office tasks under the job) and document checklist (jobs section)
JOB_STEPS: dict[str, tuple[list[str], list[str]]] = {
    "GST": (["Collect sales and purchase registers", "Reconcile with GSTR-2B", "Prepare GSTR-3B working", "File return and share ARN"],
            ["Sales register received", "Purchase register received", "GSTR-2B downloaded", "Client approval on working", "ARN shared"]),
    "ROC": (["Prepare AOC-4 draft", "Prepare MGT-7 draft", "Collect director DSC", "File forms on MCA"],
            ["Audited financials received", "Board report signed", "DSC valid", "SRN shared with client"]),
    "KYC": (["Collect KYC documents", "Verify PAN and Aadhaar", "Update records", "Share confirmation"],
            ["PAN copy", "Address proof", "Board resolution", "Bank form signed"]),
    "TDS": (["Download Form 26AS", "Prepare TDS computation", "Generate challans", "File return"],
            ["Deductee master updated", "Challans verified", "FVU generated", "Form 16A issued"]),
    "Payroll": (["Collect attendance inputs", "Process salary", "File PF/ESI challans", "Share payslips"],
                ["Attendance sheet", "Salary revision letters", "PF challan", "ESI challan", "Payslips shared"]),
    "Accounts": (["Download bank statements", "Match entries", "Investigate differences", "Close reconciliation"],
                 ["Bank statement", "Ledger export", "Reconciliation sign-off"]),
    "Labour": (["Prepare ESI return", "Prepare PF ECR", "Resolve UAN mismatches", "File and share receipts"],
               ["Employee list", "ECR file", "ESI contribution sheet", "Receipts shared"]),
    "IPR": (["Search trademark records", "Prepare renewal form TM-R", "Client approval", "File renewal"],
            ["Registration certificate", "Power of attorney", "Renewal fee paid"]),
    "FSSAI": (["Collect licence documents", "Update product list", "Schedule site verification", "Submit renewal"],
              ["Old licence copy", "Lab test reports", "Layout plan", "Water analysis report"]),
    "Secretarial": (["Draft minutes", "Circulate to directors", "Collect signatures", "Update statutory registers"],
                    ["Notice of meeting", "Attendance sheet", "Signed minutes"]),
    "Advisory": (["Gather requirements", "Draft content", "Client review", "Publish updates"],
                 ["Brief received", "Draft approved", "Go-live confirmation"]),
    "Income Tax": (["Collect Form 16 / 26AS", "Compute income", "Client confirmation", "File return and e-verify"],
                   ["Form 16", "AIS / TIS downloaded", "Capital gains statements", "ITR-V verified"]),
    "Audit": (["Prepare audit schedules", "Fixed asset verification", "Ledger scrutiny", "Respond to auditor queries"],
              ["Trial balance", "Fixed asset register", "Confirmations received"]),
}

JOBS_EXPLICIT = [
    # title, category, client, source (ticket key / project key / None), priority, assignee, status, due days
    ("GST Return Filing ({pm})", "GST", "brigade", ("ticket", "t03"), "HIGH", "anitha", "PLANNED", 8),
    ("ROC Annual Filing", "ROC", "trident", ("project", "annual_compliance"), "NORMAL", "me", "IN_PROGRESS", 13),
    ("Client KYC Update", "KYC", "blueleaf", None, "HIGH", "ravi", "IN_PROGRESS", -1),
    ("Website Content Update", "Advisory", "desai", None, "LOW", "priya", "PLANNED", 18),
    ("Director Meeting Follow-up", "Secretarial", "megha", ("project", None), "NORMAL", "mohan", "READY", 11),
    ("ESI & PF Compliance", "Labour", "nivah", None, "HIGH", "deepak", "BLOCKED", -2),
    ("Trademark Renewal", "IPR", "kavya", ("ticket", "t21"), "NORMAL", "anitha", "IN_PROGRESS", 16),
    ("Payroll Processing ({cm})", "Payroll", "starline", None, "HIGH", "me", "IN_PROGRESS", 1),
    ("Bank Reconciliation ({pm})", "Accounts", "pixelsoft", None, "LOW", "ravi", "PLANNED", 15),
    ("Incorporation Draft Review", "ROC", "apex", ("project", "incorporation"), "NORMAL", "priya", "READY", 14),
    ("FSSAI Licence Renewal Filing", "FSSAI", "nivah", ("project", "fssai_renewal"), "HIGH", "me", "IN_PROGRESS", 5),
]
JOB_GENERATED = [
    ("GST Return Filing ({pm})", "GST"), ("TDS Return (Q2)", "TDS"), ("Payroll Processing ({cm})", "Payroll"),
    ("Bank Reconciliation ({pm})", "Accounts"), ("ROC Annual Filing", "ROC"), ("ITR Filing - Individuals", "Income Tax"),
    ("Statutory Audit Support", "Audit"), ("Client KYC Update", "KYC"), ("ESI & PF Compliance", "Labour"),
    ("Advance Tax Computation", "Income Tax"), ("Board Meeting Minutes", "Secretarial"), ("FSSAI Annual Return", "FSSAI"),
    ("Trademark Objection Follow-up", "IPR"), ("GSTR-9 Annual Return", "GST"),
]
JOB_GENERATED_COUNT = 43

TASKS_EXPLICIT = [
    # key, title, description, project, status, priority, assignee, due days, due time
    ("s01", "Follow up with GST officer", "Call and share the documents", "gst_revocation", "IN_PROGRESS", "HIGH", "me", 0, "10:00"),
    ("s02", "Prepare FSSAI renewal application", "Collect and verify documents", "fssai_renewal", "TODO", "HIGH", "me", 0, "11:00"),
    ("s03", "Review client documents (Brigade Babycare)", "Verify PAN, GST and incorporation docs", "gst_revocation", "IN_PROGRESS", "NORMAL", "me", 0, "14:00"),
    ("s04", "Update project status", "Update timeline and next steps", "prac2fa", "TODO", "NORMAL", "me", 0, "16:30"),
    ("s05", "Plan next week", "Review pending items and plan", None, "TODO", "LOW", "me", 0, "17:30"),
    ("s06", "Share standup notes with team", "Post action items in the team channel", None, "DONE", "LOW", "me", 0, "09:00"),
    ("s07", "Prepare board resolution draft", "Draft resolution for registered office change", "annual_compliance", "DONE", "NORMAL", "me", 0, "08:30"),
    ("s08", "Send GST revocation draft to client", "Share the reply draft for review", "gst_revocation", "TODO", "HIGH", "me", 1, "11:00"),
    ("s09", "Collect bank statements for KYC", "Waiting for the client to send statements", "kyc_refresh", "BLOCKED", "NORMAL", "me", 2, "12:00"),
    ("s10", "Draft FSSAI compliance checklist", "List licence conditions and pending items", "fssai_renewal", "TODO", "NORMAL", "me", 3, "15:00"),
    ("s11", "Reconcile TDS challans Q2", "Match challans with deductee records", "tds_prep", "TODO", "HIGH", "me", -2, "17:00"),
    ("s12", "Call vendor about banking NOC", "Pending NOC from HDFC Bank", None, "TODO", "NORMAL", "me", -1, "12:00"),
    ("s13", "Review Prac2FA rollout plan", "Check the pilot client list and dates", "prac2fa", "IN_PROGRESS", "NORMAL", "me", 4, "11:00"),
    ("s14", "Prepare Q3 billing summary", "Unbilled hours by client", None, "TODO", "LOW", "me", 6, "16:00"),
    ("s15", "Book auditor meeting", "Fix a date with the statutory auditor", "audit_ready", "TODO", "LOW", "me", 8, "11:00"),
]
TEAM_TASK_TITLES = [
    "Verify client PAN and Aadhaar", "Download GSTR-2B for {pm}", "Prepare invoice register", "Update compliance calendar",
    "Follow up on pending documents", "Draft engagement letter", "Prepare DIR-3 KYC forms", "Check MCA master data",
    "Update client contact details", "Prepare payroll inputs", "File PF/ESI challan", "Scan and upload KYC documents",
    "Draft reply to GST notice", "Prepare working papers", "Review trial balance", "Book client meeting",
    "Prepare TDS computation", "Collect Form 26AS", "Update trademark status tracker", "Prepare FSSAI renewal checklist",
    "Raise invoice for completed work", "Send payment reminder to client", "Review website copy", "Update SOP document",
    "Prepare minutes of board meeting", "Reconcile vendor ledger", "Verify e-way bills", "Archive closed files",
    "Prepare MIS report", "Organise client folder",
]

RECURRING = [
    # key, name, target, title template, frequency, interval, weekdays, next days, status, priority, assignee, client
    ("r_gst", "Monthly GST Filing", "JOB", "GST Return Filing ({month})", "MONTHLY", 1, [], 3, "ACTIVE", "HIGH", "anitha", "brigade"),
    ("r_tds", "TDS Payment", "TASK", "TDS Payment - {month}", "MONTHLY", 3, [], 9, "ACTIVE", "HIGH", "priya", "kavya"),
    ("r_roc", "ROC Compliance Reminder", "TASK", "ROC annual filing check", "MONTHLY", 12, [], 17, "ACTIVE", "NORMAL", "me", "trident"),
    ("r_payroll", "Payroll Processing", "JOB", "Payroll Processing ({month})", "MONTHLY", 1, [], 2, "ACTIVE", "HIGH", "deepak", "starline"),
    ("r_review", "Weekly Team Review", "TASK", "Weekly team review notes", "WEEKLY", 1, [0], 4, "ACTIVE", "NORMAL", "me", None),
    ("r_bankrec", "Bank Reconciliation", "JOB", "Bank Reconciliation ({month})", "MONTHLY", 1, [], 12, "ACTIVE", "NORMAL", "ravi", "pixelsoft"),
    ("r_advtax", "Advance Tax Instalment", "TASK", "Advance tax computation", "MONTHLY", 3, [], 24, "PAUSED", "NORMAL", "mohan", "desai"),
    ("r_mis", "Monthly MIS Request", "SERVICE_TICKET", "Monthly MIS report request", "MONTHLY", 1, [], 10, "ACTIVE", "LOW", "anitha", "nivah"),
]

APPROVALS = [
    # key, title, description, type, priority, amount, status, requester, approver, due days, created days ago
    ("a1", "Approve purchase request", "Office laptop for design team (PROC-2026-0041)", "PROCUREMENT", "MEDIUM", "78500", "PENDING", "priya", "me", 0, 1),
    ("a2", "Vendor payment - Prac2FA", "Hosting and SMS gateway charges for the Prac2FA rollout", "VENDOR", "HIGH", "125000", "PENDING", "anitha", "me", 0, 2),
    ("a3", "Director's Resolution - Desai Holdings", "Board resolution for change of registered office", "LEGAL_REVIEW", "MEDIUM", None, "PENDING", "mohan", "me", 2, 1),
    ("a4", "Leave request - 2 days", "Casual leave for a family function", "LEAVE", "LOW", None, "PENDING", "ravi", "anitha", 3, 1),
    ("a5", "Purchase of new monitors", "IT equipment for four workstations", "PROCUREMENT", "MEDIUM", "64000", "PENDING", "deepak", "mohan", 1, 2),
    ("a6", "Annual insurance renewal", "Office premises and equipment insurance", "EXPENSE", "LOW", "38500", "APPROVED", "me", "anitha", -3, 8),
    ("a7", "Client fee revision - Nivah Foods", "Revised retainer for FY 2026-27", "BUDGET", "HIGH", "240000", "APPROVED", "anitha", "me", -5, 10),
    ("a8", "Travel reimbursement - Mumbai client visit", "Flight and hotel for the Kavya Exports hearing", "EXPENSE", "LOW", "12450", "REJECTED", "ravi", "me", -2, 6),
]

MEETINGS = [
    # key, title, description, day, start, minutes, location, url, organizer, attendees, type, client, project
    ("m_nivah", "Client Call - Nivah Foods", "Follow-up on FSSAI renewal", 0, "11:30", 45, "Phone", None, "me", ("anitha",), "CLIENT", "nivah", "fssai_renewal"),
    ("m_website", "Client Call - Website Project", "Discuss requirements and timeline", 0, "14:00", 60, None, "https://meet.example.com/website-project", "priya", ("me",), "CLIENT", "pracsphere", "website"),
    ("m_prac2fa", "Project Review - Prac2FA", "Sprint review and rollout plan", 0, "16:00", 45, "Conference Room 2", None, "me", ("ravi", "deepak"), "PROJECT", None, "prac2fa"),
    ("m_brigade", "Review GST Revocation Draft", "Walk through the reply with Brigade Babycare", 1, "10:00", 60, None, "https://meet.example.com/brigade", "anitha", ("me",), "CLIENT", "brigade", "gst_revocation"),
    ("m_trident", "ROC Filing Kick-off - Trident Labs", "Plan AOC-4 and MGT-7 timelines", 2, "15:00", 60, "Client office, Whitefield", None, "priya", ("me", "mohan"), "CLIENT", "trident", "annual_compliance"),
    ("m_audit", "Audit Planning - Desai Holdings", "Audit schedules and responsibilities", 4, "11:00", 90, None, "https://meet.example.com/desai-audit", "mohan", ("me",), "CLIENT", "desai", "audit_ready"),
    ("m_q4", "Q4 Planning Meeting", "Targets, staffing and the compliance calendar", 6, "10:30", 90, "Board Room", None, "me", ("anitha", "ravi", "priya", "deepak", "mohan"), "INTERNAL", None, None),
    ("m_kavya", "Trademark Hearing Prep - Kavya Exports", "Prepare arguments for the objection hearing", -1, "15:00", 60, None, "https://meet.example.com/kavya", "anitha", ("me",), "CLIENT", "kavya", "trademark"),
    ("m_onboard", "Onboarding Call - ABC Traders", "Engagement scope and document list", -3, "12:00", 45, None, "https://meet.example.com/abc", "anitha", ("me",), "CLIENT", "abc", "onboarding_abc"),
]
STANDUP_DAYS = (-3, -2, -1, 0, 1, 2, 3, 4)

# Projects section (prj_projects) statuses: office ACTIVE is not a project status there.
VALID_PRJ_STATUSES = ("PLANNED", "IN_PROGRESS", "ON_HOLD", "COMPLETED", "CANCELLED")
PRJ_STATUS_OF = {"ACTIVE": "IN_PROGRESS"}
PRJ_STATUS = {"website": "IN_PROGRESS", "kyc_refresh": "ON_HOLD", "trademark": "ON_HOLD", "onboarding_abc": "PLANNED"}
# visible project tags (older seeds wrote the literal "demo-seed"; the row ids are the purge marker)
PRJ_TAGS = {
    "gst_revocation": "GST, Revocation", "fssai_renewal": "FSSAI, Licence", "website": "Website, Advisory", "prac2fa": "Internal, Security",
    "onboarding_abc": "Onboarding, GST", "annual_compliance": "ROC, Annual", "tds_prep": "TDS, Quarterly", "payroll_setup": "Payroll, PF/ESI",
    "trademark": "Trademark, IPR", "incorporation": "Incorporation, ROC", "kyc_refresh": "KYC, Banking", "audit_ready": "Audit, FY 2025-26",
    "esi_pf_reg": "ESI, PF", "roc_return_fy25": "ROC, Annual Return",
}

# Area modules in scripts/demo_seed_areas/: each has build(ctx, plan) adding rows with ctx.id(...) ids.
# Seed and purge build all of them unless --areas names a subset (purge then deletes the core rows plus only those areas).
AREAS: tuple[str, ...] = (
    "office_library", "approvals", "personal", "health", "finance", "banking", "legal", "family", "assets", "learning", "travel",
    "projects_section", "service_desk", "catalog_config", "work_items", "recurring_series", "workspaces_reports", "global_extras",
    "global_round3",
)


# ============================================================================ plan
def build_plan(ctx: Ctx, office_ws: Any, areas: tuple[str, ...] | None = None) -> Plan:  # noqa: PLR0915 - one flat data script
    from app.modules.global_productivity.models import InboxItem, Notification, StarredRecord
    from app.modules.jobs.models import JobChecklistItem, JobComment, JobDocument, JobMeta, JobTimeEntry
    from app.modules.jobs.service import next_job_reference
    from app.modules.office_advanced.models import ActivityEvent, Meeting, MeetingAttendee
    from app.modules.office_core.models import Client, Job, Project, ServiceTicket, Task
    from app.modules.office_core.service import reference_code
    from app.modules.office_operations.models import (
        ApprovalRequest,
        ApprovalStage,
        ApprovalStageApprover,
        RecurringDefinition,
        RecurringOccurrence,
    )
    from app.modules.office_screens.models import (
        OfficeCommunicationRecord,
        OfficeDocumentRecord,
        OfficeMeetingRecord,
        OfficeTimesheetEntry,
    )
    from app.modules.personal_core.models import PersonalCalendarEvent
    from app.modules.personal_planning.models import PersonalReminder
    from app.modules.projects.models import PrjProject
    from app.modules.work_screens.models import WorkApprovalMeta, WorkWorkspaceFavorite
    from app.modules.approvals.models import ApprovalState

    p = Plan()
    org, actor, ws = ctx.org_id, ctx.actor_id, ctx.ws["OFFICE"]
    personal_ws = ctx.ws.get("PERSONAL", ws)
    fmt = {"pm": ctx.month(-1), "pm2": ctx.month(-2), "cm": ctx.month(0)}
    audit = {"created_by_user_id": actor}

    def stamp(created: datetime, updated: datetime | None = None) -> dict[str, Any]:
        updated = updated or created
        return {"created_at": created, "updated_at": max(created, updated)}

    # ---------------------------------------------------------------- clients
    client_ids: dict[str, UUID] = {}
    client_names: dict[str, str] = {}
    for i, (key, name, company, contact, email, phone, status, notes) in enumerate(CLIENTS):
        client_ids[key] = p.add(
            Client, ctx.id("client", key), workspace_id=ws, reference_code=Lazy(lambda s: reference_code("CLI")),
            name=name, company_name=company, email=email, phone=phone, status=status,
            notes=f"Contact: {contact}. {notes}", **audit, **stamp(ctx.ago(60 * 24 * (120 - i * 6)), ctx.ago(60 * 24 * (i + 1))),
        )
        client_names[key] = name

    # --------------------------------------------------------------- projects
    project_ids: dict[str, UUID] = {}
    project_names: dict[str, str] = {}
    for i, (key, name, client, owner, status, start, end, desc) in enumerate(PROJECTS):
        project_ids[key] = p.add(
            Project, ctx.id("project", key), workspace_id=ws, reference_code=Lazy(lambda s: reference_code("PRJ")), name=name,
            description=desc, client_id=client_ids.get(client) if client else None, status=status,
            start_date=ctx.day(start), end_date=ctx.day(end), owner_user_id=ctx.who(owner, f"project:{key}"),
            **audit, **stamp(ctx.at(min(start, -2) - 3, "10:00"), ctx.ago(60 * (5 + i * 9))),
        )
        project_names[key] = name

    # ---------------------------------------------------------------- tickets
    ticket_ids: dict[str, UUID] = {}
    ticket_rows: dict[str, dict[str, Any]] = {}
    for i, (key, title, client, project, status, prio, who, due_d, due_t, created_ago) in enumerate(TICKETS):
        created = ctx.at(-(created_ago if created_ago <= 2 else created_ago * 3 + 4), "10:30")
        resolved = ctx.at(min(due_d, -1), "15:00") if status in ("RESOLVED", "CLOSED") else None
        values = dict(
            workspace_id=ws, reference_code=Lazy(lambda s: reference_code("TKT")), title=title.format(**fmt),
            description=f"{title.format(**fmt)} for {client_names[client]}.", client_id=client_ids[client],
            project_id=project_ids.get(project) if project else None, status=status, priority=prio,
            assigned_to_user_id=ctx.who(who, f"ticket:{key}"), due_at=ctx.at(due_d, due_t), resolved_at=resolved,
            **audit, **stamp(created, ctx.ago(10 + i * 47) if status not in ("CLOSED", "CANCELLED") else created + timedelta(days=2)),
        )
        ticket_ids[key] = p.add(ServiceTicket, ctx.id("ticket", key), **values)
        ticket_rows[key] = values

    # ------------------------------------------------------------------- jobs
    jobs: list[dict[str, Any]] = []
    open_cycle = ["IN_PROGRESS", "PLANNED", "IN_PROGRESS", "READY", "BLOCKED", "IN_PROGRESS", "PLANNED"]
    open_due = [-3, 2, 4, 6, 9, 12, 15, 19, 23, 27, 33, -1, 8, 11, 17]
    prio_cycle = ["NORMAL", "HIGH", "NORMAL", "LOW", "HIGH", "NORMAL", "URGENT", "NORMAL", "LOW"]
    project_keys = [k for k, *_r in PROJECTS if _r[3] in ("ACTIVE", "PLANNED")]
    for i, (title, cat, client, source, prio, who, status, due_d) in enumerate(JOBS_EXPLICIT):
        jobs.append(dict(key=f"j{i:02d}", title=title, cat=cat, client=client, source=source, prio=prio, who=who, status=status, due=due_d))
    for i in range(JOB_GENERATED_COUNT):
        title, cat = JOB_GENERATED[i % len(JOB_GENERATED)]
        completed = i % 11 in (4, 9)
        cancelled = i == 21
        status = "CANCELLED" if cancelled else "COMPLETED" if completed else open_cycle[i % len(open_cycle)]
        due = -(2 + i % 9) if (completed or cancelled) else open_due[i % len(open_due)]
        source = None
        if i % 4 == 1:
            source = ("project", project_keys[i % len(project_keys)])
        elif i % 6 == 2:
            open_tickets = [t[0] for t in TICKETS if t[4] not in ("CLOSED", "CANCELLED", "RESOLVED")]
            source = ("ticket", open_tickets[i % len(open_tickets)])
        jobs.append(dict(key=f"g{i:02d}", title=title, cat=cat, client=ACTIVE_CLIENTS[(i * 5 + 3) % len(ACTIVE_CLIENTS)],
                         source=source, prio=prio_cycle[i % len(prio_cycle)], who=None, status=status, due=due))

    job_ids: dict[str, UUID] = {}
    # generated jobs first: the mock's headline jobs then get the newest numbers (JOB-1084 style)
    for i, j in sorted(enumerate(jobs), key=lambda e: (e[1]["key"].startswith("j"), -e[0])):
        key = j["key"]
        assignee = ctx.who(j["who"], f"job:{key}", me_share=0.15)
        due_at = ctx.at(j["due"], "18:00")
        created = ctx.now - timedelta(days=(1 + i % 5) if i % 9 == 0 else 8 + (i * 7) % 30, hours=i % 7)
        start_at = created + timedelta(days=1) if j["status"] not in ("PLANNED", "READY") else None
        project_id = ticket_id = None
        if j["source"] and j["source"][0] == "project" and j["source"][1]:
            project_id = project_ids[j["source"][1]]
        if j["source"] and j["source"][0] == "ticket":
            ticket_id = ticket_ids[j["source"][1]]
        done = j["status"] == "COMPLETED"
        completed_at = min(ctx.now - timedelta(hours=3 + i), due_at - timedelta(hours=6)) if done else None
        if completed_at and completed_at < created:
            completed_at = created + timedelta(days=3)
        updated = completed_at or ctx.ago(30 + i * 53)
        office_ref = Lazy(lambda s: next_job_reference(s, office_ws))
        job_ids[key] = p.add(
            Job, ctx.id("job", key), workspace_id=ws, reference_code=office_ref, title=j["title"].format(**fmt),
            description=f"{j['title'].format(**fmt)} for {client_names[j['client']]}. Coordinate with the client for any missing inputs.",
            ticket_id=ticket_id, project_id=project_id, client_id=client_ids[j["client"]], status=j["status"], priority=j["prio"],
            assigned_to_user_id=assignee, start_at=start_at, due_at=due_at, completed_at=completed_at,
            **audit, **stamp(created, updated),
        )
        j.update(id=job_ids[key], assignee=assignee, due_at=due_at, created=created, completed_at=completed_at)
    p.sequential.add(Job)  # numbering counts existing codes

    # job meta, document checklist and time entries (top-level Jobs section)
    stage_of = {"PLANNED": "PENDING", "READY": "PENDING", "IN_PROGRESS": "REVIEW", "BLOCKED": "ON_HOLD"}
    for i, j in enumerate(jobs):
        steps, docs = JOB_STEPS[j["cat"]]
        status = j["status"]
        est = 180 + (i % 6) * 60
        logged_parts = [] if status in ("PLANNED", "READY", "CANCELLED") else [45 + (i * 17) % 90, 30 + (i * 11) % 75, 60][: 1 + i % 3]
        progress = 100 if status == "COMPLETED" else min(90, round(100 * sum(logged_parts) / est)) if logged_parts else 0
        org_row = {"organization_id": org, "workspace_id": ws, **audit}
        p.add(JobMeta, ctx.id("jobmeta", j["key"]), job_id=j["id"], stage=stage_of.get(status), progress_percent=progress,
              category=j["cat"], team="Compliance Team" if j["cat"] not in ("Advisory", "Accounts") else "Advisory Team",
              requester_label=next(c[3] for c in CLIENTS if c[0] == j["client"]), labels=[j["cat"], client_names[j["client"]]],
              estimated_minutes=est, **org_row, **stamp(j["created"]))
        docs_done = len(docs) if status == "COMPLETED" else (i % (len(docs) + 1)) if status != "PLANNED" else 0
        for n, title in enumerate(docs):
            done = n < docs_done
            p.add(JobChecklistItem, ctx.id("jobcheck", j["key"], str(n)), job_id=j["id"], position=n + 1, title=title,
                  item_type="MANDATORY" if n < 3 else "OPTIONAL", assignee_user_id=j["assignee"],
                  due_date=(j["due_at"] - timedelta(days=len(docs) - n)).date(), status="COMPLETED" if done else "NOT_STARTED",
                  completed_at=j["created"] + timedelta(days=n + 1) if done else None, **org_row, **stamp(j["created"]))
        for n, minutes in enumerate(logged_parts):
            day = min(ctx.today - timedelta(days=n * 2 + i % 3), (j["completed_at"] or ctx.now).astimezone(ctx.tz).date())
            start = datetime.combine(day, time(10 + n * 2, 0), tzinfo=ctx.tz).astimezone(UTC)
            p.add(JobTimeEntry, ctx.id("jobtime", j["key"], str(n)), job_id=j["id"], entry_code=f"TE-{n + 1:03d}",
                  user_id=j["assignee"], description=steps[min(n, len(steps) - 1)], entry_date=day, started_at=start,
                  ended_at=start + timedelta(minutes=minutes), duration_minutes=minutes,
                  entry_type=["TASK", "REVIEW", "FILING", "CALL"][n % 4], billable=j["cat"] != "Advisory", status="LOGGED",
                  **org_row, **stamp(start + timedelta(minutes=minutes)))

    # comments and documents on the headline jobs (Jobs detail: Comments / Documents tabs; metadata only, no file bytes)
    comment_bodies = [
        ("UPDATE", "Reconciliation completed. Pending client approval for final submission."),
        ("COMMENT", "Client confirmed the figures on call; sharing the working paper today."),
        ("INSTRUCTION", "Please attach the acknowledgement once filed and update the checklist."),
        ("NOTE", "Two purchase invoices are missing from the register; follow up with accounts."),
    ]
    doc_specs = [("Working Paper.xlsx", "WORKING_PAPER", "COMPLETED", "application/vnd.ms-excel", 92_000),
                 ("Client Inputs.pdf", "INPUT", "RECEIVED", "application/pdf", 245_000),
                 ("Acknowledgement.pdf", "FINAL", "PENDING", "application/pdf", 64_000)]
    for i, j in enumerate(jobs[: len(JOBS_EXPLICIT)]):
        org_row = {"organization_id": org, "workspace_id": ws}
        for n, (kind, body) in enumerate(comment_bodies[: 2 + i % 3]):
            author = ctx.who(["priya", "anitha", "me", "ravi"][(i + n) % 4], f"jobcomment:{j['key']}:{n}")
            when = min(ctx.now - timedelta(minutes=120 + n * 300 + i * 17), j["created"] + timedelta(days=1 + n))
            p.add(JobComment, ctx.id("jobcomment", j["key"], str(n)), job_id=j["id"], parent_id=None, kind=kind, body=body,
                  mentions=[], attachments=[], pinned=n == 0, internal=kind in ("NOTE", "INSTRUCTION"), resolved=False,
                  created_by_user_id=author, **org_row, **stamp(when))
        for n, (name, cat, status, ctype, size) in enumerate(doc_specs[: 2 + i % 2]):
            p.add(JobDocument, ctx.id("jobdoc", j["key"], str(n)), job_id=j["id"], doc_code=f"DOC-{n + 1:03d}", name=name,
                  category=cat, doc_version=1, status=status, content_type=ctype, size_bytes=size, storage_ref=None, file_id=None,
                  uploaded_by_user_id=j["assignee"], system_generated=False, created_by_user_id=j["assignee"], **org_row,
                  **stamp(j["created"] + timedelta(days=1 + n)))

    # ------------------------------------------------------------------ tasks
    def task(key: str, title: str, desc: str | None, status: str, prio: str, assignee: UUID, due_at: datetime | None,
             created: datetime, *, job_id: UUID | None = None, ticket_id: UUID | None = None, project_id: UUID | None = None) -> None:
        completed_at = None
        if status == "DONE":
            completed_at = min(ctx.now - timedelta(minutes=20), (due_at or ctx.now) + timedelta(hours=1))
            completed_at = max(completed_at, created + timedelta(hours=1))
        updated = completed_at or (created + timedelta(hours=2) if status == "TODO" else min(ctx.now, created + timedelta(days=1)))
        p.add(Task, ctx.id("task", key), workspace_id=ws, reference_code=Lazy(lambda s: reference_code("TSK")), title=title,
              description=desc, job_id=job_id, ticket_id=ticket_id, project_id=project_id, status=status, priority=prio,
              assigned_to_user_id=assignee, start_at=None, due_at=due_at, completed_at=completed_at,
              **audit, **stamp(created, min(updated, ctx.now)))

    for i, (key, title, desc, project, status, prio, who, due_d, due_t) in enumerate(TASKS_EXPLICIT):
        task(key, title, desc, status, prio, ctx.who(who, f"task:{key}"), ctx.at(due_d, due_t),
             ctx.at(min(due_d, 0) - (2 if i % 5 == 0 else 6 + i % 10), "09:15"), project_id=project_ids.get(project) if project else None)
    team_status = ["TODO", "IN_PROGRESS", "TODO", "DONE", "TODO", "BLOCKED", "IN_PROGRESS", "DONE", "TODO", "TODO"]
    team_due = [-1, 0, 1, 2, 3, 5, 7, 10, 14, -4, 4, 6]
    for i, title in enumerate(TEAM_TASK_TITLES):
        due_d = team_due[i % len(team_due)]
        project = PROJECTS[i % len(PROJECTS)][0] if i % 3 != 2 else None
        task(f"tt{i:02d}", title.format(**fmt), None, team_status[i % len(team_status)], prio_cycle[(i + 2) % len(prio_cycle)],
             ctx.who(None, f"teamtask:{i}", me_share=0.12), ctx.at(due_d, ["10:00", "12:00", "15:00", "17:00"][i % 4]),
             ctx.at(min(due_d, 0) - (3 if i % 7 == 0 else 8 + i % 14), "11:00"), project_id=project_ids.get(project) if project else None)
    # work steps of each job (Office > Jobs "Checklist" = tasks of the job)
    for i, j in enumerate(jobs):
        steps = JOB_STEPS[j["cat"]][0][: 3 + i % 2]
        n_steps = len(steps)
        if j["status"] == "COMPLETED":
            done = n_steps
        elif j["status"] == "CANCELLED":
            done = 0
        elif j["status"] in ("IN_PROGRESS", "BLOCKED"):
            done = max(1, n_steps // 2 + (i % 2) - 1)
        else:
            done = i % 2
        for n, title in enumerate(steps):
            if j["status"] == "CANCELLED":
                status = "CANCELLED"
            elif n < done:
                status = "DONE"
            elif n == done and j["status"] == "BLOCKED":
                status = "BLOCKED"
            elif n == done and j["status"] == "IN_PROGRESS":
                status = "IN_PROGRESS"
            else:
                status = "TODO"
            due_at = j["due_at"] - timedelta(days=(n_steps - 1 - n) * 2)
            if status in ("TODO", "IN_PROGRESS", "BLOCKED"):
                if j["due_at"] > ctx.now:
                    due_at = max(due_at, min(j["due_at"], ctx.at(1 + n - done, "18:00")))
                elif n > done:  # overdue job: only the current step is late, the rest are re-planned
                    due_at = ctx.at(n - done, "18:00")
            task(f"{j['key']}s{n}", title, f"Step {n + 1} of {j['title'].format(**fmt)}", status, "NORMAL" if n else j["prio"],
                 j["assignee"], due_at, j["created"] + timedelta(hours=1), job_id=j["id"])

    # -------------------------------------------------------------- recurring
    for i, (key, name, target, tmpl, freq, interval, weekdays, next_d, status, prio, who, client) in enumerate(RECURRING):
        nxt = ctx.at(next_d, "09:00")
        p.add(RecurringDefinition, ctx.id("recurring", key), workspace_id=ws, name=name, target_type=target, title_template=tmpl,
              description_template=f"Auto-generated: {name}", status=status, frequency=freq, interval=interval, weekdays=weekdays,
              day_of_month=nxt.astimezone(ctx.tz).day if freq == "MONTHLY" else None, timezone=str(ctx.tz),
              start_at=ctx.at(-180, "09:00"), end_at=None, next_run_at=nxt, missed_run_policy="SKIP", default_priority=prio,
              assigned_to_user_id=ctx.who(who, f"recurring:{key}"), client_id=client_ids.get(client) if client else None,
              **audit, **stamp(ctx.at(-180, "09:00"), ctx.ago(60 * 24 * (i + 2))))
        period = {"MONTHLY": 30 * interval, "WEEKLY": 7 * interval, "DAILY": 1}[freq]
        for n in (1, 2):
            sched = nxt - timedelta(days=period * n)
            p.add(RecurringOccurrence, ctx.id("occurrence", key, str(n)), definition_id=ctx.id("recurring", key),
                  scheduled_for=sched, status="GENERATED" if status == "ACTIVE" or n == 2 else "SKIPPED",
                  generated_record_type={"JOB": "office.job", "TASK": "office.task", "SERVICE_TICKET": "office.service_ticket"}[target],
                  **stamp(sched))

    # --------------------------------------------------------------- approvals
    from app.modules.approvals.numbering import next_request_number
    from app.modules.approvals.policy import load_policy

    async def approval_number(s: Any, type_code: str, at: datetime) -> str:
        policy = await load_policy(s, org)
        return await next_request_number(s, org, prefix=policy.numbering_prefix, type_code=type_code, at=at)

    for key, title, desc, rtype, prio, amount, status, requester, approver, due_d, created_ago in APPROVALS:
        req_by = ctx.who(requester, f"approval-req:{key}")
        appr = ctx.who(approver, f"approval-appr:{key}")
        if appr == req_by:
            appr = ctx.actor_id if req_by != ctx.actor_id else next((u for u in ctx.pool if u != req_by), req_by)
        created = ctx.at(-created_ago, "11:15")
        decided = None if status == "PENDING" else created + timedelta(days=1, hours=3)
        req_id = p.add(ApprovalRequest, ctx.id("approval", key), workspace_id=ws, title=title, description=desc, record_type=None,
                       record_id=None, status=status, current_stage_order=1, requested_by_user_id=req_by, completed_at=decided,
                       **stamp(created, decided or created))
        stage_id = p.add(ApprovalStage, ctx.id("approval-stage", key), request_id=req_id, stage_order=1, name="Manager approval",
                         mode="ANY", status={"PENDING": "ACTIVE"}.get(status, status), **stamp(created))
        p.add(ApprovalStageApprover, ctx.id("approval-approver", key), stage_id=stage_id, approver_user_id=appr,
              decision=None if status == "PENDING" else status, comment="Not within the travel policy." if status == "REJECTED" else None,
              decided_at=decided, **stamp(created))
        p.add(WorkApprovalMeta, ctx.id("approval-meta", key), request_id=req_id, request_type=rtype, priority=prio,
              amount=Decimal(amount) if amount else None, due_at=ctx.at(due_d, "17:00"), organization_id=org, workspace_id=ws,
              created_by_user_id=req_by, **stamp(created))
        p.add(ApprovalState, ctx.id("approval-state", key), request_id=req_id, organization_id=org, workspace_id=ws,
              created_by_user_id=req_by, routing={"source": "MANUAL", "note": SEED_TAG}, sla_paused_seconds=0, archive_reopen_count=0,
              display_number=Lazy(lambda s, t=rtype, a=created: approval_number(s, t, a)), **stamp(created))
    p.sequential.add(ApprovalState)

    # ---------------------------------------------------------------- meetings
    office_people = [ctx.me_id] + [u for u in ctx.pool if u != ctx.me_id]
    meeting_specs: list[dict[str, Any]] = []
    for d in STANDUP_DAYS:
        weekend = ctx.day(d).weekday() >= 5
        meeting_specs.append(dict(key=f"m_standup_{d + 10:02d}", title="Team Standup", desc="Daily sync meeting", day=d, start="09:30",
                                  minutes=30, location=None, url="https://meet.example.com/team-standup", organizer="me",
                                  attendees=tuple(office_people), type="INTERNAL", client=None, project=None,
                                  status="CANCELLED" if weekend else ("COMPLETED" if d < 0 else "SCHEDULED")))
    for key, title, desc, d, start, minutes, loc, url, org_by, attendees, mtype, client, project in MEETINGS:
        meeting_specs.append(dict(key=key, title=title, desc=desc, day=d, start=start, minutes=minutes, location=loc, url=url,
                                  organizer=org_by, attendees=attendees, type=mtype, client=client, project=project,
                                  status="COMPLETED" if d < 0 else "SCHEDULED"))
    for m in meeting_specs:
        starts = ctx.at(m["day"], m["start"])
        ends = starts + timedelta(minutes=m["minutes"])
        organizer = ctx.who(m["organizer"], f"meeting:{m['key']}")
        attendees: list[tuple[str, UUID]] = []  # (key part, user): standups by user id, others by hint
        for a in m["attendees"]:
            uid = a if isinstance(a, UUID) else ctx.who(a, f"meeting:{m['key']}:{a}")
            attendees.append((str(a), uid))
        attendee_ids = [uid for _k, uid in attendees if uid != organizer]
        attendee_ids = list(dict.fromkeys(attendee_ids))
        created = min(starts, ctx.now) - timedelta(days=3)
        p.add(Meeting, ctx.id("meeting", m["key"]), workspace_id=ws, title=m["title"], description=m["desc"], starts_at=starts,
              ends_at=ends, timezone=str(ctx.tz), location=m["location"], meeting_url=m["url"], status=m["status"],
              record_type="office.project" if m["project"] else None, record_id=project_ids.get(m["project"]) if m["project"] else None,
              organizer_user_id=organizer, notes=None, **stamp(created))
        seen: set[UUID] = set()
        for part, uid in attendees:  # every hint gets a stable id; the organizer / duplicates are only reserved
            row_id = ctx.id("meeting-attendee", m["key"], part)
            if uid == organizer or uid in seen:
                p.reserve(MeetingAttendee, row_id)
                continue
            seen.add(uid)
            p.add(MeetingAttendee, row_id, meeting_id=ctx.id("meeting", m["key"]), user_id=uid, **stamp(created))
        p.add(OfficeMeetingRecord, ctx.id("office-meeting", m["key"]), workspace_id=ws, title=m["title"], meeting_type=m["type"],
              description=m["desc"], client_id=client_ids.get(m["client"]) if m["client"] else None,
              client_name=client_names.get(m["client"]) if m["client"] else None,
              project_name=project_names.get(m["project"]) if m["project"] else None, starts_at=starts, ends_at=ends,
              location=m["location"], meeting_url=m["url"], organizer_user_id=organizer,
              participants=[ctx.name(organizer)] + [ctx.name(u) for u in attendee_ids],
              agenda=m["desc"], minutes="Discussed status and next steps." if m["status"] == "COMPLETED" else None,
              decisions=[], action_items=[], linked_work=[], status="CANCELLED" if m["status"] == "CANCELLED" else m["status"],
              **audit, **stamp(created))

    # -------------------------------------------- personal events and reminders (the focus user)
    personal_events = [
        ("pe_focus", "Focus Time", "Deep work", 0, "07:30", 120, None, False),
        ("pe_plan", "Plan Tomorrow", "Personal", 0, "17:45", 15, None, False),
        ("pe_dinner", "Family Dinner", "Personal", 0, "19:30", 90, "Home", False),
        ("pe_gym", "Gym Session", "Morning workout", 1, "06:30", 60, "Fitness First", False),
        ("pe_doctor", "Doctor appointment - Dr. Reddy", "Annual health check-up", 3, "18:00", 30, "Apollo Clinic", False),
        ("pe_trip", "Weekend trip to Coorg", "Family trip", 9, "00:00", 60 * 24, "Coorg", True),
    ]
    for key, title, desc, d, start, minutes, loc, all_day in personal_events:
        starts = ctx.at(d, start)
        p.add(PersonalCalendarEvent, ctx.id("personal-event", key), workspace_id=personal_ws, owner_user_id=ctx.me_id, title=title,
              description=desc, starts_at=starts, ends_at=starts + timedelta(minutes=minutes), all_day=all_day, timezone=str(ctx.tz),
              location=loc, status="SCHEDULED", created_by_user_id=ctx.me_id, **stamp(ctx.ago(60 * 24 * 2)))
    reminders = [
        ("pr_kyc", "Submit Bank KYC documents", "HDFC Bank - remaining documents", 0, "17:00"),
        ("pr_call", "Call parents", None, 0, "20:30"),
        ("pr_rent", "Pay office rent", "Transfer before 10 AM", 1, "09:00"),
        ("pr_trip", "Plan weekend trip", "Book stay in Coorg", 2, "10:00"),
        ("pr_insurance", "Renew health insurance", "Policy expires next week", 5, "11:00"),
    ]
    for key, title, notes, d, at in reminders:
        p.add(PersonalReminder, ctx.id("personal-reminder", key), workspace_id=personal_ws, owner_user_id=ctx.me_id, title=title,
              notes=notes, scheduled_at=ctx.at(d, at), status="SCHEDULED", created_by_user_id=ctx.me_id, **stamp(ctx.ago(60 * 24)))

    # ---------------------------------------------------------- notifications
    first_job = jobs[0]
    notifications = [
        ("n01", "ticket.updated", "ATTENTION", f"{ctx.name(ctx.who('anitha', 'n'))} updated a ticket", ticket_rows["t01"]["title"], "office.service_ticket", ticket_ids["t01"], "service-tickets", 10, False),
        ("n02", "comment.mention", "ATTENTION", f"{ctx.name(ctx.who('ravi', 'n'))} mentioned you", "Name Reservation: please check the proposed names", "office.service_ticket", ticket_ids["t02"], "service-tickets", 95, False),
        ("n03", "approval.requested", "URGENT", "Approval needed: Vendor payment - Prac2FA", "Rs 1,25,000 requested for hosting and SMS gateway", "office.approval", ctx.id("approval", "a2"), "approvals", 130, False),
        ("n04", "task.assigned", "ATTENTION", "You were assigned a task", "Prepare FSSAI renewal application", "office.task", ctx.id("task", "s02"), "tasks", 300, False),
        ("n05", "reminder.due", "ATTENTION", "Reminder: Submit Bank KYC documents", "Due today at 5:00 PM", None, None, None, 55, False),
        ("n06", "comment.added", "INFO", f"{ctx.name(ctx.who('priya', 'n'))} commented on a job", "Reconciliation completed. Pending client approval for final submission.", "office.job", first_job["id"], "jobs", 360, True),
        ("n07", "job.status_changed", "INFO", f"{ctx.name(ctx.who('priya', 'n'))} moved a job to In Progress", jobs[1]["title"].format(**fmt), "office.job", jobs[1]["id"], "jobs", 380, True),
        ("n08", "document.uploaded", "INFO", "New document uploaded", "Nivah Foods - FSSAI Documents", None, None, "documents", 60 * 26, True),
        ("n09", "system.maintenance", "INFO", "Scheduled maintenance", "PracWorkOS maintenance window on Sunday, 2:00 AM - 3:00 AM", None, None, None, 60 * 50, True),
        ("n10", "approval.approved", "INFO", "Approval approved", "Client fee revision - Nivah Foods", "office.approval", ctx.id("approval", "a7"), "approvals", 60 * 70, True),
        ("n11", "job.assigned", "ATTENTION", "You were assigned a job", jobs[7]["title"].format(**fmt), "office.job", jobs[7]["id"], "jobs", 60 * 30, True),
        ("n12", "project.updated", "INFO", "Project deadline moved", "Annual Compliance 2026 end date changed", "office.project", project_ids["annual_compliance"], "projects", 60 * 96, True),
    ]
    for key, ntype, prio, title, body, rtype, rid, route, minutes_ago, read in notifications:
        created = ctx.ago(minutes_ago)
        p.add(Notification, ctx.id("notification", key), user_id=ctx.me_id, workspace_id=ws, notification_type=ntype, priority=prio,
              title=title, body=body, record_type=rtype, record_id=rid,
              route=f"/workspaces/{ws}/{route}" if route and route != "approvals" else ("/approvals" if route else None),
              dedupe_key=f"{SEED_TAG}:{org.hex[:8]}:{key}", payload={"source": SEED_TAG}, read_at=created + timedelta(minutes=30) if read else None,
              **stamp(created))

    # ------------------------------------------------------------------ inbox
    inbox = [
        ("i1", "Client shared documents for GST revocation", 'Rahul Mehta: "Please find the documents for GST revocation. Kindly confirm if anything else is required."',
         "OFFICE", "email", "NORMAL", None, ctx.at(0, "10:24"), ["GST", "Brigade Babycare"], True,
         {"from": "Rahul Mehta <rahul@brigadebabycare.example.com>", "attachments": ["Board Resolution.pdf", "Authorisation Letter.pdf", "GST Return Summary.xlsx", "Financials.pdf"]}),
        ("i2", "FSSAI renewal - check status", "Check with client if site verification is completed and proceed.", "OFFICE", "whatsapp", "HIGH",
         ctx.at(0, "18:00"), ctx.at(0, "09:42"), ["Task"], True, {"from": "Kiran Rao (Nivah Foods)"}),
        ("i3", "New enquiry from website", "Service: Company Registration | Name: Arjun Reddy | Phone: +91 97400 55667", "OFFICE", "form", "NORMAL",
         None, ctx.at(0, "08:15"), ["Enquiry"], True, {"form": "Website contact form"}),
        ("i4", "Plan Q4 work and team meeting", "Need to prepare Q4 plan and schedule team meeting.", "PERSONAL", "note", "NORMAL",
         None, ctx.at(0, "07:50"), ["Planning"], False, {}),
        ("i5", "Follow up with vendor for banking NOC", "Pending NOC from HDFC. Call vendor and get update.", "BANKING", "manual", "HIGH",
         ctx.at(1, "12:00"), ctx.at(-1, "17:18"), ["Follow-up"], False, {}),
        ("i6", "Courier received - original share certificates", "Logged at reception for Apex Innovations.", "OFFICE", "manual", "LOW",
         None, ctx.at(-3, "12:40"), ["Courier"], False, {}),
    ]
    for n, (key, title, body, wtype, source, prio, due, created, tags, triage, extra) in enumerate(inbox):
        if created > ctx.now:
            created = ctx.now - timedelta(minutes=5 + n * 7)
        p.add(InboxItem, ctx.id("inbox", key), user_id=ctx.me_id, workspace_id=ctx.ws.get(wtype, ws), title=title, body=body,
              status="DONE" if key == "i6" else "OPEN", priority=prio, due_at=due, source_type=source,
              metadata_json={"tags": tags, "triage": triage, "source": SEED_TAG, **extra}, **stamp(created))

    # ---------------------------------------------------------- office activity
    names = {k: ctx.name(ctx.who(k, "activity")) for k in ("me", "anitha", "ravi", "priya", "deepak", "mohan")}
    activity = [
        ("ae01", "office.service_ticket.updated", "anitha", "office.service_ticket", ticket_ids["t01"], f"{names['anitha']} updated GST Filing ticket", 120),
        ("ae02", "office.task.completed", "ravi", "office.task", ctx.id("task", "j02s0"), f"{names['ravi']} completed Client KYC verification", 240),
        ("ae03", "office.document.uploaded", "mohan", None, None, f"{names['mohan']} uploaded documents - TDS Return - Kavya Exports", 360),
        ("ae04", "office.project.created", "priya", "office.project", project_ids["annual_compliance"], f"{names['priya']} created a new project - Annual Compliance 2026 - Trident Labs", 60 * 25),
        ("ae05", "office.approval.requested", "me", "office.approval", ctx.id("approval", "a3"), f"{names['me']} requested approval - Director's Resolution - Desai Holdings", 60 * 26),
        ("ae06", "office.job.status_changed", "priya", "office.job", jobs[1]["id"], f"{names['priya']} moved a job to In Progress - {jobs[1]['title'].format(**fmt)}", 380),
        ("ae07", "office.comment.added", "ravi", "office.service_ticket", ticket_ids["t02"], f"{names['ravi']} added a comment - Name Reservation", 180),
        ("ae08", "office.client.created", "anitha", "office.client", client_ids["abc"], f"{names['anitha']} added client ABC Traders", 60 * 24 * 5),
        ("ae09", "office.job.assigned", "me", "office.job", jobs[5]["id"], f"ESI & PF Compliance assigned to {ctx.name(jobs[5]['assignee'])}", 60 * 50),
        ("ae10", "office.service_ticket.resolved", "anitha", "office.service_ticket", ticket_ids["t13"], f"{names['anitha']} resolved LUT filing for exports", 60 * 24 * 4),
        ("ae11", "office.recurring.run", None, "office.recurring", ctx.id("recurring", "r_gst"), "Recurring run generated Monthly GST Filing", 60 * 24 * 6),
        ("ae12", "office.meeting.completed", "anitha", "office.meeting", ctx.id("meeting", "m_kavya"), f"{names['anitha']} completed Trademark Hearing Prep - Kavya Exports", 60 * 22),
        ("ae13", "office.timesheet.submitted", "deepak", None, None, f"{names['deepak']} submitted timesheet for the week", 60 * 30),
        ("ae14", "office.task.created", "me", "office.task", ctx.id("task", "s08"), f"{names['me']} created task - Send GST revocation draft to client", 60 * 8),
    ]
    for key, etype, who, rtype, rid, summary, minutes_ago in activity:
        when = ctx.ago(minutes_ago)
        p.add(ActivityEvent, ctx.id("activity", key), workspace_id=ws, event_type=etype,
              actor_user_id=ctx.who(who, "activity") if who else None, record_type=rtype, record_id=rid, summary=summary,
              metadata_json={"source": SEED_TAG}, occurred_at=when, **stamp(when))

    # ------------------------------------------------------------- documents
    documents = [
        ("d1", "Board Resolution.pdf", "brigade", "gst_revocation", "CLIENT_DOCUMENT", "PDF", "CLIENT", 245_000, ["GST"]),
        ("d2", "Authorisation Letter.pdf", "brigade", "gst_revocation", "CLIENT_DOCUMENT", "PDF", "CLIENT", 180_000, ["GST"]),
        ("d3", "GST Return Summary.xlsx", "brigade", "gst_revocation", "WORKING_PAPER", "EXCEL", "INTERNAL", 92_000, ["GST", "Working"]),
        ("d4", "Financials FY 2025-26.pdf", "desai", "audit_ready", "CLIENT_DOCUMENT", "PDF", "CLIENT", 512_000, ["Audit"]),
        ("d5", "FSSAI Licence Copy.pdf", "nivah", "fssai_renewal", "CLIENT_DOCUMENT", "PDF", "CLIENT", 330_000, ["FSSAI"]),
        ("d6", "TDS Working Q2.xlsx", "kavya", None, "WORKING_PAPER", "EXCEL", "INTERNAL", 76_000, ["TDS"]),
        ("d7", "Engagement Letter - ABC Traders.docx", "abc", "onboarding_abc", "TEMPLATE", "WORD", "TEMPLATE", 48_000, ["Onboarding"]),
        ("d8", "Trademark Application TM-A.pdf", "kavya", "trademark", "CLIENT_DOCUMENT", "PDF", "CLIENT", 610_000, ["Trademark"]),
    ]
    for n, (key, name, client, project, cat, dtype, origin, size, tags) in enumerate(documents):
        p.add(OfficeDocumentRecord, ctx.id("document", key), workspace_id=ws, name=name, description=f"{name} for {client_names[client]}",
              client_id=client_ids[client], client_name=client_names[client], project_name=project_names.get(project) if project else None,
              category=cat, doc_type=dtype, origin=origin, access_level="INTERNAL", size_bytes=size, version_label="v1", versions=[],
              tags=tags, required_documents=[], location_path=f"/Clients/{client_names[client]}", **audit,
              **stamp(ctx.ago(60 * (6 + n * 20))))

    # --------------------------------------------------------- communications (codes from the Office numbering hook)
    from app.modules.office_screens.service import numbered
    from app.shared.crud.scope import ResolvedScope

    rs = ResolvedScope(user_id=actor, organization_id=org, workspace_id=ws)

    def office_code(model: Any, column: str, prefix: str, start: int = 1001, width: int = 0) -> Lazy:
        async def make(s: Any) -> str:
            values = await numbered(model, column, prefix, start, width)(s, rs, {})
            return values[column]

        return Lazy(make)

    comms = [
        ("c1", "EMAIL", "GST revocation documents received", "Rahul Mehta", "rahul@brigadebabycare.example.com", "brigade", "OPEN", 0, 1),
        ("c2", "WHATSAPP", "FSSAI site verification date", "Kiran Rao", None, "nivah", "PENDING", 0, 2),
        ("c3", "CALL", "Name approval discussion", "Karthik Menon", None, "apex", "COMPLETED", -1, None),
        ("c4", "EMAIL", "Revised fee proposal FY 2026-27", "Kiran Rao", "accounts@nivahfoods.example.com", "nivah", "CLOSED", -4, None),
        ("c5", "EMAIL", "Trademark hearing notice", "Kavya Nair", "kavya@kavyaexports.example.com", "kavya", "OPEN", -1, 3),
        ("c6", "CALL", "Bank KYC - pending board resolution", "Neha Kapoor", None, "blueleaf", "PENDING", -2, 1),
    ]
    for n, (key, channel, subject, contact, email, client, status, d, follow) in enumerate(comms):
        when = min(ctx.at(d, "11:00"), ctx.now - timedelta(minutes=40 + n * 9))
        p.add(OfficeCommunicationRecord, ctx.id("communication", key), workspace_id=ws,
              ref_no=office_code(OfficeCommunicationRecord, "ref_no", "COM", 1, 3), channel=channel, audience="CLIENT",
              subject=subject, body=f"{subject}. Logged by the team.", contact_name=contact, contact_email=email,
              client_id=client_ids[client], client_name=client_names[client], owner_user_id=ctx.who(None, f"comm:{key}", 0.3),
              occurred_at=when, follow_up_date=ctx.day(follow) if follow is not None else None, participants=[contact],
              tags=[], attachments=[], history=[], status=status, **audit, **stamp(when))
    p.sequential.add(OfficeCommunicationRecord)

    # ------------------------------------------------------------- timesheets
    for n in range(18):
        uid = ctx.who(None, f"timesheet:{n}", 0.3)
        j = jobs[(n * 3) % len(jobs)]
        work_day = ctx.today - timedelta(days=n % 8)
        hours = Decimal(str([1.5, 2, 0.5, 3, 1, 2.5][n % 6]))
        status = "APPROVED" if n % 8 > 4 else "SUBMITTED" if n % 8 > 1 else "DRAFT"
        p.add(OfficeTimesheetEntry, ctx.id("timesheet", str(n)), workspace_id=ws, entry_no=office_code(OfficeTimesheetEntry, "entry_no", "TS"),
              work_date=work_day, user_id=uid, title=j["title"].format(**fmt), description=None, work_type="JOB",
              billing_type="BILLABLE" if n % 5 else "NON_BILLABLE", hours=hours, client_id=client_ids[j["client"]],
              client_name=client_names[j["client"]], project_name=None, linked_record_type="office.job", linked_record_id=j["id"],
              checklist=[], status=status, approver_user_id=actor if status == "APPROVED" else None,
              approved_at=ctx.now - timedelta(days=1) if status == "APPROVED" else None, review_note=None,
              created_by_user_id=uid, **stamp(datetime.combine(work_day, time(18, 0), tzinfo=ctx.tz).astimezone(UTC)))
    p.sequential.add(OfficeTimesheetEntry)

    # ------------------------------------------------------- projects section mirror (prj_projects)
    health = {"IN_PROGRESS": "ON_TRACK", "ON_HOLD": "AT_RISK", "PLANNED": "ON_TRACK", "COMPLETED": "ON_TRACK", "CANCELLED": "ON_TRACK"}
    prj_ids: dict[UUID, str] = {}
    for i, (key, name, client, owner, status, start, end, desc) in enumerate(PROJECTS):
        owner_id = ctx.who(owner, f"project:{key}")
        status = PRJ_STATUS.get(key, PRJ_STATUS_OF.get(status, status))
        prj_ids[ctx.id("prj-project", key)] = status
        p.add(PrjProject, ctx.id("prj-project", key), organization_id=org, workspace_id=ws, code=None, name=name,
              subtitle=client_names.get(client) if client else "Internal", description=desc,
              project_type="CLIENT" if client else "INTERNAL", category="Compliance", status=status,
              health=health.get(status, "ON_TRACK") if key != "tds_prep" else "AT_RISK",
              priority=["HIGH", "MEDIUM", "MEDIUM", "LOW"][i % 4], progress=100 if status == "COMPLETED" else (i * 13) % 85,
              start_date=ctx.day(start), due_date=ctx.day(end), completed_on=ctx.day(end) if status == "COMPLETED" else None,
              owner_name=ctx.name(owner_id), owner_user_id=owner_id, client_name=client_names.get(client) if client else None,
              estimated_hours=Decimal(40 + i * 12), tags=PRJ_TAGS[key], **audit, **stamp(ctx.at(min(start, -2) - 3, "10:00")))

    async def fix_prj_status(s: Any, dry: bool, report: Counter) -> None:
        """Older seeds wrote status ACTIVE (not a project status): move those rows to the planned status."""
        from sqlalchemy import update

        for rid, status in prj_ids.items():
            if dry:
                continue
            res = await s.execute(update(PrjProject).where(PrjProject.id == rid, PrjProject.status.notin_(VALID_PRJ_STATUSES))
                                  .values(status=status))
            report["prj_projects (status fixed)"] += res.rowcount or 0
        if dry:
            return
        for key, tags in PRJ_TAGS.items():
            res = await s.execute(update(PrjProject).where(PrjProject.id == ctx.id("prj-project", key), PrjProject.tags == SEED_TAG)
                                  .values(tags=tags))
            report["prj_projects (tags fixed)"] += res.rowcount or 0

    p.fixups.append(fix_prj_status)

    # ------------------------------------------------------------------ stars
    stars = [
        ("office.project", project_ids["gst_revocation"]), ("office.project", project_ids["prac2fa"]),
        ("office.job", jobs[0]["id"]), ("office.job", jobs[1]["id"]),
        ("office.service_ticket", ticket_ids["t01"]), ("office.service_ticket", ticket_ids["t11"]),
        ("office.task", ctx.id("task", "s01")), ("office.task", ctx.id("task", "s02")),
    ]
    for n, (rtype, rid) in enumerate(stars):
        p.add(StarredRecord, ctx.id("star", str(rid)), user_id=ctx.me_id, record_type=rtype, record_id=rid,
              **stamp(ctx.ago(60 * (2 + n * 13))))
    for wtype in ("OFFICE", "PERSONAL"):
        if wtype in ctx.ws:
            p.add(WorkWorkspaceFavorite, ctx.id("ws-favorite", wtype), organization_id=org, workspace_id=ctx.ws[wtype],
                  user_id=ctx.me_id, is_pinned=True, created_by_user_id=ctx.me_id, **stamp(ctx.ago(60 * 24 * 7)))

    # ---------------------------------------------- area modules (scripts/demo_seed_areas/<area>.py)
    for area in [a for a in AREAS if not areas or a in areas]:  # AREAS order: later areas use earlier areas' rows
        importlib.import_module(f"demo_seed_areas.{area}").build(ctx, p)
    return p


# ============================================================================ db phases
def org_slug(name: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", name.lower()))[:64] or "organization"


async def ensure_organization(session: Any, args: argparse.Namespace) -> None:
    """``--create-org``: find or create the TEAM organization ``--org-name`` owned by ``--user-email``.

    Uses the identity service the app uses for its own organizations (``_seed_enterprise_defaults`` for the
    owner role and its backfill of the ORGANIZATION-scoped owner grant, repository ``add_organization`` /
    ``add_organization_membership``): the same owner membership + grant ``_provision_individual_organization``
    writes.  There is no public TEAM-organization service or endpoint yet.  The id is deterministic (``uuid5``) so a
    re-run finds it.  ``--activate`` then switches the user's active organization with the service's
    ``set_active_organization`` (what POST /identity/me/active-organization calls).
    """
    from sqlalchemy import func, select

    from app.modules.identity_access.constants import (
        OrganizationKind,
        OrganizationMembershipSource,
        OrganizationMembershipStatus,
        OrganizationStatus,
    )
    from app.modules.identity_access.models import Organization, OrganizationMembership, User
    from app.modules.identity_access.service import IdentityAccessService, normalize_email

    service = IdentityAccessService(session)
    async with session.begin():
        user = (await session.execute(select(User).where(User.email_normalized == normalize_email(args.user_email)))).scalar_one_or_none()
        if user is None:
            raise SystemExit(f"--create-org: user {args.user_email} does not exist (run bootstrap_identity first).")
        slug = org_slug(args.org_name)
        org = (await session.execute(select(Organization).where(
            (Organization.slug == slug) | (func.lower(Organization.name) == args.org_name.strip().lower()),
            Organization.kind != "PLATFORM"))).scalars().first()
        if org is None:
            owner_role = await service._seed_enterprise_defaults()  # noqa: SLF001 - the app's owner-role bootstrap
            org = await service.repository.add_organization(Organization(
                id=uuid5(NAMESPACE, f"organization|{slug}"), slug=slug, name=args.org_name.strip(),
                kind=OrganizationKind(args.org_kind).value, status=OrganizationStatus.ACTIVE.value, region="IN", locale="en-IN",
                timezone=args.tz, created_by_user_id=user.id))
            print(f"Created {org.kind} organization {org.name} ({org.id})")
        if await service.repository.get_organization_membership(org.id, user.id) is None:
            await service.repository.add_organization_membership(OrganizationMembership(
                organization_id=org.id, user_id=user.id, status=OrganizationMembershipStatus.ACTIVE.value,
                source=OrganizationMembershipSource.BOOTSTRAP.value, is_owner=True))
            # the enterprise bootstrap backfills the ORGANIZATION-scoped owner grant for every active owner membership
            await service._seed_enterprise_defaults()  # noqa: SLF001
        org_id, user_id, active = org.id, user.id, user.primary_organization_id
    if args.activate and active != org_id:
        await service.set_active_organization(user_id, org_id)
        print(f"Active organization of {args.user_email} is now {args.org_name}")
    args.org_id, args.org_name = str(org_id), None


async def resolve_org(session: Any, args: argparse.Namespace) -> Any:
    from sqlalchemy import func, select

    from app.modules.identity_access.models import Organization

    stmt = select(Organization)
    if args.org_id:
        stmt = stmt.where(Organization.id == UUID(args.org_id))
    elif args.org_slug:
        stmt = stmt.where(Organization.slug == args.org_slug)
    else:
        stmt = stmt.where(func.lower(Organization.name) == args.org_name.strip().lower())
    rows = (await session.execute(stmt)).scalars().all()
    if not rows:
        raise SystemExit("Organization not found.")
    if len(rows) > 1:
        raise SystemExit(f"{len(rows)} organizations match; use --org-id ({', '.join(str(r.id) for r in rows)}).")
    org = rows[0]
    if org.kind == "PLATFORM":
        raise SystemExit("The PLATFORM organization cannot hold workspaces; pick a tenant organization.")
    return org


async def load_members(session: Any, org_id: UUID) -> list[tuple[UUID, str, str, bool]]:
    from sqlalchemy import select

    from app.modules.identity_access.models import OrganizationMembership, User

    rows = (
        await session.execute(
            select(User.id, User.display_name, User.email, OrganizationMembership.is_owner)
            .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
            .where(OrganizationMembership.organization_id == org_id, OrganizationMembership.status == "ACTIVE",
                   User.status == "ACTIVE")
            .order_by(OrganizationMembership.created_at)
        )
    ).all()
    return [(r[0], r[1], r[2], bool(r[3])) for r in rows]


def first_key(display_name: str) -> str:
    return (display_name or "").strip().split(" ")[0].lower()


async def ensure_demo_people(session: Any, ctx: Ctx, members: list[tuple[UUID, str, str, bool]], dry: bool, report: Counter) -> None:
    """Demo team users (no password: they cannot sign in) + their organization membership."""
    from sqlalchemy import select

    from app.modules.identity_access.models import OrganizationMembership, User

    taken = {first_key(name) for _u, name, _e, _o in members}
    for key, display in DEMO_PEOPLE:
        if key in taken:
            continue
        uid = ctx.id("user", key)
        ctx.people[key] = uid
        ctx.names[uid] = display
        if dry:
            if await session.get(User, uid) is None:
                report["users (demo team)"] += 1
            continue
        if await session.get(User, uid) is None:
            last = display.split(" ")[-1].lower()
            email = f"{key}.{last}.{ctx.org_id.hex[:8]}@{DEMO_EMAIL_DOMAIN}"
            session.add(User(id=uid, email=email, email_normalized=email, display_name=display, status="ACTIVE",
                             primary_organization_id=ctx.org_id))
            await session.flush()
            report["users (demo team)"] += 1
        exists = (
            await session.execute(select(OrganizationMembership.id).where(
                OrganizationMembership.organization_id == ctx.org_id, OrganizationMembership.user_id == uid))
        ).first()
        if exists is None:
            session.add(OrganizationMembership(id=ctx.id("org-membership", key), organization_id=ctx.org_id, user_id=uid,
                                               status="ACTIVE", source="MANUAL", is_owner=False))
            report["organization memberships"] += 1
    if not dry:
        await session.flush()


async def ensure_workspaces(session: Any, ctx: Ctx, actor: Any, dry: bool, report: Counter) -> dict[str, bool]:
    """Find or create the 10 mock workspaces.  Returns {type: created_now}."""
    from sqlalchemy import select

    from app.modules.identity_access.constants import WorkspaceType
    from app.modules.identity_access.models import Membership, MembershipRole, Role, Workspace
    from app.modules.identity_access.schemas import WorkspaceCreate
    from app.modules.identity_access.service import IdentityAccessService

    created: dict[str, bool] = {}
    for wtype, name, _desc, _extra in WORKSPACES:
        slug = f"{wtype.lower().replace('_', '-')}{WORKSPACE_SLUG_SUFFIX}"
        async with session.begin():
            rows = (
                await session.execute(
                    select(Workspace).where(Workspace.organization_id == ctx.org_id, Workspace.workspace_type == wtype,
                                            Workspace.status == "ACTIVE").order_by(Workspace.created_at)
                )
            ).scalars().all()
        # other '*-demo-seed' workspaces of this type (the shared ones of workspaces_reports) are never "the" workspace
        rows = [w for w in rows if w.slug == slug or not w.slug.endswith(WORKSPACE_SLUG_SUFFIX)]
        existing = next((w for w in rows if w.slug == slug), None) or (rows[0] if rows else None)
        if existing is not None:
            ctx.ws[wtype] = existing.id
            created[wtype] = False
            continue
        report["workspaces"] += 1
        created[wtype] = True
        if dry:
            ctx.ws[wtype] = ctx.id("workspace", wtype)
            continue
        if actor.primary_organization_id == ctx.org_id:
            workspace = await IdentityAccessService(session).create_workspace(
                ctx.actor_id, WorkspaceCreate(name=name, workspace_type=WorkspaceType(wtype), slug=slug))
            ctx.ws[wtype] = workspace.id
        else:
            # identity create_workspace always targets the actor's primary organization; mirror it here.
            async with session.begin():
                ws_id = ctx.id("workspace", wtype)
                session.add(Workspace(id=ws_id, organization_id=ctx.org_id, name=name, slug=slug, workspace_type=wtype,
                                      owner_user_id=ctx.actor_id))
                await session.flush()
                membership = Membership(workspace_id=ws_id, organization_id=ctx.org_id, user_id=ctx.actor_id, status="ACTIVE")
                session.add(membership)
                await session.flush()
                owner_role = (await session.execute(select(Role.id).where(Role.key == "workspace_owner"))).scalar_one()
                session.add(MembershipRole(membership_id=membership.id, role_id=owner_role))
            ctx.ws[wtype] = ws_id
    return created


async def finish_workspaces(session: Any, ctx: Ctx, created: dict[str, bool]) -> None:
    """All Workspaces profile + 'workspace.created' event + Settings sync for workspaces created now."""
    from app.modules.all_workspaces_screens import governance as gov
    from app.modules.all_workspaces_screens.profile_sync import sync_to_settings

    for wtype, _name, desc, _extra in WORKSPACES:
        if not created.get(wtype):
            continue
        async with session.begin():
            profile = await gov.ensure_profile(session, ctx.org_id, ctx.actor_id, ctx.ws[wtype])
            profile.description = desc
            profile.visibility = profile.visibility or "MEMBERS"
            gov.log_event(session, ctx.org_id, ctx.actor_id, "workspace.created", f"{_name} created", "Demo data workspace",
                          workspace_id=ctx.ws[wtype], data={"source": SEED_TAG})
            await session.flush()
            await sync_to_settings(session, ctx.org_id, ctx.actor_id, ctx.ws[wtype], profile)


async def ensure_memberships(session: Any, ctx: Ctx, dry: bool, report: Counter) -> None:
    """Office: every pool member.  Other workspaces: the focus user plus a few demo people."""
    from sqlalchemy import select

    from app.core.problem_details import AppError
    from app.modules.identity_access.models import Membership, MembershipRole, Role
    from app.modules.identity_access.service import IdentityAccessService

    wanted: list[tuple[UUID, UUID]] = [(ctx.ws["OFFICE"], uid) for uid in ctx.pool]
    for wtype, _n, _d, extra in WORKSPACES:
        if wtype == "OFFICE" or wtype not in ctx.ws:
            continue
        wanted.append((ctx.ws[wtype], ctx.me_id))
        wanted += [(ctx.ws[wtype], ctx.people[k]) for k in extra if k in ctx.people]
    identity = IdentityAccessService(session)
    for ws_id, uid in wanted:
        async with session.begin():
            exists = (await session.execute(select(Membership.id).where(Membership.workspace_id == ws_id,
                                                                         Membership.user_id == uid))).first()
        if exists is not None:
            continue
        report["workspace memberships"] += 1
        if dry:
            continue
        try:
            await identity.add_member(ctx.actor_id, ws_id, uid)
        except AppError:
            # The actor cannot manage this (pre-existing) workspace: add the member row like add_member does.
            await session.rollback()
            async with session.begin():
                membership = Membership(id=ctx.id("membership", str(ws_id), str(uid)), workspace_id=ws_id,
                                        organization_id=ctx.org_id, user_id=uid, status="ACTIVE")
                session.add(membership)
                await session.flush()
                role = (await session.execute(select(Role.id).where(Role.key == "workspace_member"))).scalar_one()
                session.add(MembershipRole(membership_id=membership.id, role_id=role))


NATURAL_KEYS = {
    "global_starred_records": ("user_id", "record_type", "record_id"),
    "work_workspace_favorites": ("organization_id", "user_id", "workspace_id"),
    # one row per record, created on demand by the app (opening a task / pausing a series): an existing row counts as seeded
    "task_details": ("task_id",),
    "recurring_series_meta": ("definition_id",),
    # one row per key / service (partial unique indexes): a row the user already saved is kept, the seeded one skipped
    "scs_settings": ("organization_id", "key"),
    "scs_sla_targets": ("organization_id", "service_id"),
    "scs_eligibility": ("organization_id", "service_id"),
    "scs_pricing": ("organization_id", "service_id"),
    "scs_related": ("service_id", "related_service_id"),
    "health_hub_settings": ("workspace_id", "setting_key"),
    "global_calendar_labels": ("organization_id", "owner_user_id", "name"),
    "global_calendar_event_prefs": ("organization_id", "user_id", "record_type", "record_id"),
}


class _DryRunRollback(Exception):
    pass


async def insert_plan(session: Any, plan: Plan, dry: bool, report: Counter) -> None:
    from sqlalchemy import select

    for model, rows in plan.groups:
        ids = [rid for rid, _v in rows]
        existing: set[UUID] = set()
        for chunk in range(0, len(ids), 500):
            existing |= set((await session.execute(select(model.id).where(model.id.in_(ids[chunk:chunk + 500])))).scalars())
        natural = NATURAL_KEYS.get(model.__tablename__)
        if natural:
            # a row the user created by hand (e.g. a star on a seeded record) has another id: honour the unique key
            cols = [getattr(model, c) for c in natural]
            found = (await session.execute(select(*cols).where(cols[-1].in_({v[natural[-1]] for _i, v in rows})))).all()
            keys = {tuple(r) for r in found}
            existing |= {rid for rid, v in rows if tuple(v[c] for c in natural) in keys}
        missing = [(rid, v) for rid, v in rows if rid not in existing]
        report[model.__tablename__] += len(missing)
        if dry or not missing:
            continue
        for rid, values in missing:
            resolved = {}
            for k, v in values.items():
                if isinstance(v, Lazy):
                    v = v.fn(session)
                    if asyncio.iscoroutine(v):
                        v = await v
                resolved[k] = v
            session.add(model(id=rid, **resolved))
            if model in plan.sequential:
                await session.flush()
        await session.flush()


async def mirror_service_tickets(session: Any, ctx: Ctx, dry: bool, report: Counter) -> list[UUID]:
    """Service Tickets section rows for the seeded office tickets (svc numbering + activity), like its import."""
    from sqlalchemy import select

    from app.modules.office_core.models import ServiceTicket
    from app.modules.service_tickets import models as m
    from app.modules.service_tickets.service import OFFICE_PRIORITY_MAP, OFFICE_STATUS_MAP
    from app.modules.service_tickets.service_core import allocate_number, log_activity
    from app.shared.crud.scope import ResolvedScope

    rs = ResolvedScope(user_id=ctx.actor_id, organization_id=ctx.org_id, workspace_id=None)
    ids = []
    for key, *_rest in TICKETS:
        office_id = ctx.id("ticket", key)
        svc_id = ctx.id("svc-ticket", key)
        ids.append(svc_id)
        if await session.get(m.SvcTicket, svc_id) is not None:
            continue
        already = (await session.execute(select(m.SvcTicket.id).where(m.SvcTicket.source_office_ticket_id == office_id))).first()
        if already is not None:
            continue  # imported by the app's own "Import office tickets" action
        report["svc_tickets"] += 1
        if dry:
            continue
        old = await session.get(ServiceTicket, office_id)
        if old is None:
            continue
        status = OFFICE_STATUS_MAP.get(old.status, "OPEN")
        client = next((c for c in CLIENTS if ctx.id("client", c[0]) == old.client_id), None)
        extra = importlib.import_module("demo_seed_areas.service_desk").mirror_values(ctx, key, status, old.created_at, old.resolved_at)
        ticket = m.SvcTicket(
            id=svc_id, organization_id=ctx.org_id, workspace_id=old.workspace_id, created_by_user_id=old.created_by_user_id,
            number=await allocate_number(session, ctx.org_id), subject=old.title, description=old.description,
            category="Compliance", priority=OFFICE_PRIORITY_MAP.get(old.priority, "MEDIUM"), status=status, channel="EMAIL",
            team="Compliance Team", assignee_user_id=old.assigned_to_user_id, assignee_name=ctx.name(old.assigned_to_user_id),
            requester_user_id=old.created_by_user_id, client_name=client[1] if client else None,
            requester_name=client[3] if client else None, requester_email=client[4] if client else None,
            sla_policy=f"SLA-{OFFICE_PRIORITY_MAP.get(old.priority, 'MEDIUM')}", ticket_type="SERVICE_REQUEST",
            due_at=old.due_at, resolved_at=old.resolved_at, closed_at=old.resolved_at if status == "CLOSED" else None,
            source_office_ticket_id=old.id, created_at=old.created_at, updated_at=old.updated_at,
        )
        for name, value in extra.items():  # service-desk category / team / queue / unassigned / resolution fields
            setattr(ticket, name, value)
        session.add(ticket)
        await session.flush()
        await log_activity(session, rs, ticket, "TICKET_CREATED", detail=f"Imported from office ticket {old.reference_code}.", system=True)
        await session.flush()
    return ids


async def late_part(session: Any, ctx: Ctx, plan: Plan, dry: bool) -> Plan:
    """The ``plan.late`` groups, minus rows whose mirrored svc ticket does not exist (the app's own import made it)."""
    from sqlalchemy import select

    from app.modules.service_tickets import models as m

    groups = [g for g in plan.groups if g[0] in plan.late]
    mirrored = {ctx.id("svc-ticket", t[0]) for t in TICKETS}
    planned = {rid for model, rows in groups if model is m.SvcTicket for rid, _v in rows}
    existing = mirrored if dry else set((await session.execute(select(m.SvcTicket.id).where(m.SvcTicket.id.in_(mirrored)))).scalars())
    missing = mirrored - existing
    if missing:
        groups = [(model, [(rid, v) for rid, v in rows if v.get("ticket_id") not in missing or v.get("ticket_id") in planned])
                  for model, rows in groups]
    return Plan(groups=groups, sequential=plan.sequential)


# ============================================================================ purge
BOOKKEEPING_TABLES = {
    "memberships", "aw_workspace_profiles", "aw_events", "aw_workspace_visits", "settings_workspace_profiles",
    "work_workspace_favorites", "aw_health_snapshots", "aw_workspace_health_snapshots",
}


async def purge(session: Any, ctx: Ctx, report: Counter, areas: tuple[str, ...] | None = None, factory: Any = None) -> list[str]:
    from sqlalchemy import delete, func, select

    from app.core.database import Base
    from app.modules.global_productivity.models import Notification, StarredRecord
    from app.modules.identity_access.models import (
        Membership,
        OrganizationMembership,
        RoleAssignment,
        User,
        Workspace,
    )
    from app.modules.personal_library.models import PersonalActivityEvent
    from app.modules.service_catalog_screens.models import ScsActivity
    from app.modules.service_tickets import models as m

    notes: list[str] = []
    # Workspaces this script created: '*-demo-seed' slug or a deterministic id.
    async with session.begin():
        seeded_ws = (
            await session.execute(select(Workspace).where(Workspace.organization_id == ctx.org_id))
        ).scalars().all()
        seeded_ws = [w for w in seeded_ws if w.slug.endswith(WORKSPACE_SLUG_SUFFIX)
                     or w.id in {ctx.id("workspace", t) for t, *_ in WORKSPACES}]
        for wtype, *_r in WORKSPACES:
            slug = f"{wtype.lower().replace('_', '-')}{WORKSPACE_SLUG_SUFFIX}"
            ctx.ws.setdefault(wtype, next((w.id for w in seeded_ws if w.workspace_type == wtype and w.slug == slug), ctx.id("workspace", wtype)))

    plan = build_plan(ctx, office_ws=None, areas=areas)
    seeded_ids = plan.ids()
    for hook in plan.before_purge if factory is not None else []:
        await hook(factory, report)
    async with session.begin():
        svc_ids = [ctx.id("svc-ticket", t[0]) for t in TICKETS]
        res = await session.execute(delete(m.SvcTicket).where(m.SvcTicket.id.in_(svc_ids)))
        report["svc_tickets"] += res.rowcount or 0
        for model, rows in reversed(plan.groups):
            ids = [rid for rid, _v in rows] + sorted(plan.reserved.get(model, ()))
            total = 0
            for chunk in range(0, len(ids), 500):
                res = await session.execute(delete(model).where(model.id.in_(ids[chunk:chunk + 500])))
                total += res.rowcount or 0
            report[model.__tablename__] += total
        planned_models = {model for model, _rows in plan.groups}
        for model, reserved in plan.reserved.items():  # rows only fixups write (reserved, never planned)
            if model in planned_models:
                continue
            res = await session.execute(delete(model).where(model.id.in_(sorted(reserved))))
            report[model.__tablename__] += res.rowcount or 0
        # app-written rows that point at seeded records without a foreign key
        id_list = list(seeded_ids)
        for chunk in range(0, len(id_list), 500):
            part = id_list[chunk:chunk + 500]
            res = await session.execute(delete(Notification).where(Notification.record_id.in_(part)))
            report["global_notifications (about seeded records)"] += res.rowcount or 0
            res = await session.execute(delete(StarredRecord).where(StarredRecord.record_id.in_(part)))
            report["global_starred_records (on seeded records)"] += res.rowcount or 0
            # the service catalog's before_flush audit listener logs every seeded catalog row (no foreign key)
            res = await session.execute(delete(ScsActivity).where(ScsActivity.organization_id == ctx.org_id,
                                                                  (ScsActivity.ref_id.in_(part)) | (ScsActivity.request_id.in_(part))))
            report["scs_activity (about seeded records)"] += res.rowcount or 0
            # personal hook activity on seeded personal records (record_id, no foreign key)
            res = await session.execute(delete(PersonalActivityEvent).where(PersonalActivityEvent.record_id.in_(part)))
            report["personal_activity_events (about seeded records)"] += res.rowcount or 0

    # Demo team members
    demo_ids = [ctx.id("user", k) for k, _n in DEMO_PEOPLE]
    for uid in demo_ids:
        async with session.begin():
            user = await session.get(User, uid)
            if user is None:
                continue
            try:
                async with session.begin_nested():
                    res = await session.execute(delete(Membership).where(Membership.user_id == uid))
                    report["memberships (demo team)"] += res.rowcount or 0
                    await session.execute(delete(RoleAssignment).where(RoleAssignment.principal_id == uid))
                    res = await session.execute(delete(OrganizationMembership).where(OrganizationMembership.user_id == uid))
                    report["organization memberships (demo team)"] += res.rowcount or 0
                    await session.execute(delete(User).where(User.id == uid))
                    report["users (demo team)"] += 1
            except Exception as exc:  # noqa: BLE001 - keep going, report
                notes.append(f"kept demo user {user.display_name} ({uid}): still referenced ({type(exc).__name__})")

    # Workspaces created by the seeder, when nothing else lives in them
    fk_cols = []
    for table in Base.metadata.sorted_tables:
        for col in table.columns:
            if any(fk.column.table.name == "workspaces" and fk.column.name == "id" for fk in col.foreign_keys):
                fk_cols.append((table, col))
    for w in seeded_ws:
        async with session.begin():
            blockers = []
            for table, col in fk_cols:
                if table.name in BOOKKEEPING_TABLES or table.name == "workspaces":
                    continue
                count = (await session.execute(select(func.count()).select_from(table).where(col == w.id))).scalar_one()
                if count:
                    blockers.append(f"{table.name}={count}")
            if blockers:
                notes.append(f"kept workspace {w.name} ({w.id}): has other content ({', '.join(blockers[:6])})")
                continue
            try:
                async with session.begin_nested():
                    for table, col in fk_cols:
                        if table.name in BOOKKEEPING_TABLES:
                            await session.execute(table.delete().where(col == w.id))
                    # workspace role grants are mirrored into role_assignments (scope_id, no foreign key)
                    await session.execute(delete(RoleAssignment).where(RoleAssignment.scope_type == "WORKSPACE",
                                                                       RoleAssignment.scope_id == w.id))
                    res = await session.execute(delete(Workspace).where(Workspace.id == w.id))
                    report["workspaces"] += res.rowcount or 0  # rows planned by an area are already gone
            except Exception as exc:  # noqa: BLE001
                notes.append(f"kept workspace {w.name} ({w.id}): {type(exc).__name__}: {str(exc).splitlines()[0][:200]}")
    return notes


# ============================================================================ main
async def run(args: argparse.Namespace) -> int:
    import app.main  # noqa: F401 - loads every model and registers the activity listeners
    from sqlalchemy import select

    from app.core.config import get_platform_settings
    from app.core.request_context import bind_tenant_context, reset_tenant_context
    from app.core.resources import PlatformResources
    from app.modules.identity_access.models import User, Workspace
    from app.modules.identity_access.service import normalize_email

    settings = get_platform_settings()
    resources = PlatformResources(settings, owner=True)  # MIGRATION_DATABASE_URL: sees every organization
    report: Counter = Counter()
    notes: list[str] = []
    try:
        async with resources.session_factory() as session:
            if args.create_org and not args.purge:
                await ensure_organization(session, args)
            async with session.begin():
                org = await resolve_org(session, args)
            tokens = bind_tenant_context(organization_id=org.id, principal_id=None)
            try:
                async with session.begin():
                    members = await load_members(session, org.id)
                    me = None
                    if args.user_email:
                        me = (await session.execute(select(User).where(User.email_normalized == normalize_email(args.user_email)))).scalar_one_or_none()
                        if me is None or me.id not in {m[0] for m in members}:
                            raise SystemExit(f"{args.user_email} is not an active member of {org.name}.")
                    owner_id = next((m[0] for m in members if m[3]), members[0][0] if members else None)
                    if owner_id is None:
                        raise SystemExit(f"{org.name} has no active members.")
                    actor = me or await session.get(User, owner_id)
                tz = ZoneInfo(args.tz)
                now = datetime.now(UTC)
                ctx = Ctx(org_id=org.id, org_name=org.name, actor_id=actor.id, me_id=actor.id, focus=me is not None, tz=tz,
                          today=now.astimezone(tz).date(), now=now)
                for uid, name, _email, _owner in members:
                    ctx.names[uid] = name
                    ctx.people.setdefault(first_key(name), uid)
                reset_tenant_context(tokens)
                tokens = bind_tenant_context(organization_id=org.id, principal_id=actor.id)

                print(f"Organization: {org.name} ({org.id}); actor/focus user: {ctx.name(actor.id)}"
                      f"{' (focus)' if ctx.focus else ' (assignments spread across all members)'}; today={ctx.today} {args.tz}")
                if args.purge:
                    if args.dry_run:
                        raise SystemExit("--purge and --dry-run cannot be combined.")
                    for key, display in DEMO_PEOPLE:
                        ctx.people.setdefault(key, ctx.id("user", key))
                        ctx.names.setdefault(ctx.id("user", key), display)
                    ctx.pool = list(dict.fromkeys(ctx.people.values()))
                    notes = await purge(session, ctx, report, args.areas or None, resources.session_factory)
                    verb = "Deleted"
                else:
                    dry = args.dry_run
                    if not args.no_demo_people:
                        async with session.begin():
                            await ensure_demo_people(session, ctx, members, dry, report)
                    ctx.pool = list(dict.fromkeys([ctx.me_id] + [m[0] for m in members] + list(ctx.people.values())))
                    created = await ensure_workspaces(session, ctx, actor, dry, report)
                    if not dry:
                        await finish_workspaces(session, ctx, created)
                    await ensure_memberships(session, ctx, dry, report)
                    plan = None
                    try:
                        async with session.begin():
                            office_ws = await session.get(Workspace, ctx.ws["OFFICE"]) if not dry else None
                            plan = build_plan(ctx, office_ws, args.areas or None)
                            await insert_plan(session, Plan(groups=[g for g in plan.groups if g[0] not in plan.late],
                                                            sequential=plan.sequential), dry, report)
                            await mirror_service_tickets(session, ctx, dry, report)
                            await insert_plan(session, await late_part(session, ctx, plan, dry), dry, report)
                            for fixup in plan.fixups:
                                await fixup(session, dry, report)
                            if dry:
                                raise _DryRunRollback
                    except _DryRunRollback:
                        pass
                    for hook in plan.after if plan is not None and not dry else []:
                        await hook(resources.session_factory, report)
                    verb = "Would create" if dry else "Created"
            finally:
                reset_tenant_context(tokens)
    finally:
        await resources.close()

    width = max((len(k) for k in report), default=10)
    print(f"{verb} rows:")
    for key in sorted(report):
        if report[key]:
            print(f"  {key.ljust(width)}  {report[key]}")
    if not any(report.values()):
        print("  (nothing - already seeded)" if verb != "Deleted" else "  (nothing to delete)")
    for note in notes:
        print(f"NOTE: {note}")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load (or purge) PracWorkOS demo data for one organization.")
    who = parser.add_mutually_exclusive_group(required=True)
    who.add_argument("--org-id", help="organization id")
    who.add_argument("--org-slug", help="organization slug")
    who.add_argument("--org-name", help="organization name (case-insensitive, must be unique)")
    parser.add_argument("--user-email", help="the person whose Home / My Work is filled (default: spread across all members)")
    parser.add_argument("--tz", default="Asia/Kolkata", help="time zone for 'today' and times of day (default Asia/Kolkata)")
    parser.add_argument("--dry-run", action="store_true", help="report what would be created; write nothing")
    parser.add_argument("--purge", action="store_true", help="delete everything this script created in the organization")
    parser.add_argument("--no-demo-people", action="store_true", help="do not create the demo team users")
    parser.add_argument("--areas", help=f"comma-separated subset of the area modules to seed (default all: {','.join(AREAS)})")
    parser.add_argument("--create-org", action="store_true",
                        help="with --org-name and --user-email: create that organization (owned by the user) when it does not exist")
    parser.add_argument("--org-kind", default="TEAM", choices=("TEAM", "COMPANY", "ENTERPRISE"), help="kind for --create-org (default TEAM)")
    parser.add_argument("--activate", action="store_true", help="with --create-org: make it the user's active organization")
    args = parser.parse_args(argv)
    if args.create_org and not (args.org_name and args.user_email):
        parser.error("--create-org needs --org-name and --user-email")
    if args.activate and not args.create_org:
        parser.error("--activate needs --create-org")
    if args.areas:
        args.areas = tuple(a.strip() for a in args.areas.split(",") if a.strip())
        unknown = set(args.areas) - set(AREAS)
        if unknown:
            parser.error(f"unknown --areas: {', '.join(sorted(unknown))}")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # async psycopg needs it
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
