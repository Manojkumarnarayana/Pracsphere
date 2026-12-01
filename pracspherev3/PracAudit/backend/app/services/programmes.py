"""Built-in audit programmes per audit type (gap1 P2-04), seeded per firm and versioned.

Every standard below is cited by name and paragraph where known and is **UNVERIFIED**: ICAI Standards on Auditing (SA),
the Companies (Auditor's Report) Order, 2020 (CARO 2020) paragraph 3 clauses, Form 3CD (Income-tax Rules, 1962, rule 6G)
clauses, ICAI Standards on Internal Audit (SIA), RBI guidance for bank branch (LFAR, IRAC prudential norms) and concurrent
audits, and SA 501 / SA 530. They guide the work and must be checked by a professional before the content is relied on
(spec/09 OQ-P204-1). Change the content here; a higher BUILTIN_REVISION reaches existing firms as a **draft** version that
their admin reviews and activates, so engagements already running never change (decision P204-1).

Procedure tuple: (code, objective, procedure, SA/standard, assertion, required evidence, reporting items, sampling?)
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import ProgramArea, ProgramProcedure, ProgramTemplate

BUILTIN_REVISION = 1
NOTE = ("Built-in programme (gap1 P2-04). Standards cited by name/paragraph are UNVERIFIED and not final: a professional "
        "must review the procedures, citations and reporting links before relying on them.")

P = tuple[str, str, str, str, str, list[str], list[str], bool]

STATUTORY: list[tuple[str, str, list[P]]] = [
    ("A", "Planning and risk assessment", [
        ("A-1", "Agree terms of engagement", "Obtain the signed engagement letter; check the ADT-1 and s.141 eligibility on file.",
         "SA 210", "", ["Signed engagement letter", "ADT-1 / eligibility certificate"], [], False),
        ("A-2", "Understand the entity and assess risks", "Document the business, controls and risks of material misstatement.",
         "SA 315", "", ["Risk assessment memo"], [], False),
        ("A-3", "Set materiality", "Compute overall and performance materiality and document the basis.", "SA 320", "",
         ["Materiality computation"], [], False),
        ("A-4", "Fraud risk discussion", "Hold and record the team discussion on fraud risks; inquire of management.", "SA 240", "",
         ["Minutes of the team discussion"], ["CARO 3(xi)"], False),
    ]),
    ("B", "Revenue", [
        ("B-1", "Revenue is complete and accurate", "Reconcile revenue to GST returns; test a sample of invoices to dispatch and receipts.",
         "SA 500, SA 530", "Occurrence, completeness", ["Sales ledger (population)", "Sampled invoices and dispatch proof"], [], True),
        ("B-2", "Cut-off", "Test sales either side of the year end for the correct period.", "SA 330", "Cut-off",
         ["Cut-off test schedule"], [], False),
    ]),
    ("C", "Inventory", [
        ("C-1", "Attend the physical count", "Attend the count, perform test counts and trace to the final sheets.", "SA 501", "Existence",
         ["Count attendance memo", "Test-count sheets"], ["CARO 3(ii)(a)"], True),
        ("C-2", "Valuation", "Test cost and net realisable value; review slow-moving items.", "SA 500", "Valuation",
         ["Valuation working"], [], False),
        ("C-3", "Working capital limits and quarterly statements", "Where sanctioned limits exceed the CARO threshold, agree the "
         "quarterly stock statements filed with banks to the books.", "SA 500", "Accuracy",
         ["Sanction letter", "Quarterly statements and reconciliation"], ["CARO 3(ii)(b)"], False),
    ]),
    ("D", "Fixed assets", [
        ("D-1", "Additions and title", "Vouch additions; inspect title deeds for immovable property.", "SA 500", "Existence, rights",
         ["Fixed asset register", "Title deeds (copies)"], ["CARO 3(i)(a)", "CARO 3(i)(b)", "CARO 3(i)(c)"], True),
        ("D-2", "Depreciation", "Recompute depreciation as per Schedule II useful lives.", "SA 520", "Valuation",
         ["Depreciation recomputation"], ["CARO 3(i)(d)"], False),
    ]),
    ("E", "Payroll and statutory dues", [
        ("E-1", "Payroll cost and statutory dues", "Analyse monthly payroll; test PF/ESI/TDS/GST deposits for timeliness; list "
         "disputed dues.", "SA 520", "Accuracy", ["Payroll analysis", "Challans / deposit dates"], ["CARO 3(vii)(a)", "CARO 3(vii)(b)"], True),
    ]),
    ("F", "Taxation", [("F-1", "Income tax and deferred tax", "Reconcile provision to computation; review deferred tax; ask about "
                        "income surrendered in assessments.", "SA 500", "Valuation", ["Tax computation"], ["CARO 3(viii)"], False)]),
    ("G", "Related parties and loans", [
        ("G-1", "Related-party transactions", "Obtain the list; check s.177/188 approvals and disclosures.", "SA 550", "Presentation",
         ["Related-party list", "Board / audit committee approvals"], ["CARO 3(xiii)"], False),
        ("G-2", "Loans, investments and guarantees", "Check loans and guarantees given against s.185/186 and terms of repayment.",
         "SA 500", "Rights, presentation", ["Loan register"], ["CARO 3(iii)", "CARO 3(iv)"], False),
        ("G-3", "Borrowings and defaults", "Confirm borrowings; check defaults in repayment and use of term loans.", "SA 505",
         "Completeness", ["Bank confirmations"], ["CARO 3(ix)"], False),
    ]),
    ("H", "Completion", [
        ("H-1", "Subsequent events", "Review events after the balance sheet date.", "SA 560", "", ["Subsequent events memo"], [], False),
        ("H-2", "Going concern", "Assess management's going-concern evaluation.", "SA 570", "",
         ["Going-concern assessment"], ["CARO 3(xix)"], False),
        ("H-3", "Written representations", "Obtain the signed management representation letter.", "SA 580", "",
         ["Signed representation letter"], [], False),
        ("H-4", "Form the opinion", "Evaluate misstatements and form the opinion; consider key audit matters.", "SA 700, SA 701", "",
         ["Summary of misstatements", "Draft report"], [], False),
    ]),
]

TAX_AUDIT: list[tuple[str, str, list[P]]] = [
    ("T", "Form 3CD reporting", [
        ("T-1", "Books and method of accounting", "Clauses 11-14: books kept, method of accounting, ICDS, stock valuation.",
         "ICAI Guidance Note on Tax Audit", "", ["List of books examined"], ["3CD 11", "3CD 13", "3CD 14"], False),
        ("T-2", "Depreciation", "Clause 18: depreciation as per the Income-tax Act, block-wise.", "", "",
         ["Depreciation chart (IT Act)"], ["3CD 18"], False),
        ("T-3", "Payments and disallowances", "Clauses 21-26: s.40(a), 40A(3), 43B items; test cash payments over the limit.",
         "", "", ["Cash payments listing (population)", "Sampled vouchers"], ["3CD 21", "3CD 26"], True),
        ("T-4", "Loans and deposits", "Clause 31: s.269SS/269T/269ST receipts and repayments.", "", "",
         ["Loan / deposit ledger"], ["3CD 31"], False),
        ("T-5", "TDS compliance", "Clause 34: compare TDS deducted and deposited with returns; interest u/s 201(1A).", "", "",
         ["TDS returns and challans"], ["3CD 34"], True),
        ("T-6", "Quantitative details and ratios", "Clauses 35 and 40: quantitative details, turnover, gross profit and ratios.",
         "", "", ["Quantitative reconciliation"], ["3CD 35", "3CD 40"], False),
        ("T-7", "GST expenditure break-up", "Clause 44: break-up of expenditure by GST registration status.", "", "",
         ["Expenditure analysis"], ["3CD 44"], False),
    ]),
]

INTERNAL: list[tuple[str, str, list[P]]] = [
    ("P", "Procure to pay", [
        ("P-1", "Purchase approvals", "Test purchase orders against the delegation of authority.", "SIA 310 (unverified)", "Authorisation",
         ["Delegation of authority", "Sampled POs"], [], True),
        ("P-2", "Vendor master changes", "Review vendor master additions and bank-detail changes for approval.", "SIA 310 (unverified)",
         "Authorisation", ["Vendor master change log"], [], False),
    ]),
    ("O", "Order to cash", [
        ("O-1", "Credit control", "Review credit limits, ageing and write-offs.", "SIA 310 (unverified)", "Valuation",
         ["Receivables ageing"], [], False),
    ]),
    ("R", "Reporting", [
        ("R-1", "Observations and management responses", "Agree each observation with the process owner and record the response.",
         "SIA 370 (unverified)", "", ["Signed-off observation sheet"], ["Internal audit report"], False),
    ]),
]

SECRETARIAL: list[tuple[str, str, list[P]]] = [
    ("S", "Companies Act compliance", [
        ("S-1", "Board and general meetings", "Check notices, quorum, minutes and SS-1/SS-2 compliance.", "SS-1, SS-2", "",
         ["Minutes books"], ["MR-3"], False),
        ("S-2", "Statutory registers and filings", "Verify registers and MCA filings for the year.", "", "",
         ["Registers", "MCA filing list"], ["MR-3"], False),
    ]),
]

STOCK: list[tuple[str, str, list[P]]] = [
    ("K", "Stock audit (bank / lender)", [
        ("K-1", "Physical verification", "Verify stock physically on a sample basis at each location; record differences.",
         "SA 501, SA 530", "Existence", ["Stock statement (population)", "Physical verification sheets"], ["Stock audit report"], True),
        ("K-2", "Valuation and ageing", "Check valuation (lower of cost and NRV), ageing and non-moving stock.", "SA 500", "Valuation",
         ["Valuation and ageing schedule"], ["Stock audit report"], False),
        ("K-3", "Drawing power", "Recompute drawing power from the stock and debtor statements with the sanctioned margins.",
         "Sanction terms (lender)", "Accuracy", ["Sanction letter", "DP computation"], ["Stock audit report"], False),
        ("K-4", "Insurance and hypothecation", "Check insurance cover and the lender's hypothecation board at the premises.", "", "",
         ["Insurance policy", "Photographs of boards"], ["Stock audit report"], False),
    ]),
]

BANK_BRANCH: list[tuple[str, str, list[P]]] = [
    ("BB", "Bank branch statutory audit", [
        ("BB-1", "Advances: asset classification", "Test advances for classification and provisioning against the RBI prudential "
         "norms on income recognition, asset classification and provisioning (IRAC).", "RBI IRAC master circular (unverified)",
         "Valuation", ["Advances list (population)", "Sampled loan files"], ["LFAR", "Memorandum of changes"], True),
        ("BB-2", "Income leakage and interest", "Check interest application and charges on a sample of accounts.", "SA 530",
         "Accuracy", ["Interest recomputation"], ["LFAR"], True),
        ("BB-3", "Cash, balances and suspense", "Verify cash, inter-branch and suspense balances and their ageing.", "SA 500",
         "Existence", ["Cash verification certificate", "Suspense ageing"], ["LFAR"], False),
        ("BB-4", "KYC and compliance", "Review KYC compliance on a sample of new accounts.", "RBI KYC directions (unverified)", "",
         ["KYC checklist"], ["LFAR"], True),
    ]),
]

CONCURRENT: list[tuple[str, str, list[P]]] = [
    ("CC", "Concurrent audit (bank)", [
        ("CC-1", "Credit sanctions and disbursements", "Review sanctions and disbursements of the period within delegated powers.",
         "RBI concurrent-audit guidelines", "Authorisation", ["Sanction register (population)", "Sampled files"],
         ["Concurrent audit report"], True),
        ("CC-2", "Cash and treasury", "Surprise cash verification; check high-value transactions.", "", "Existence",
         ["Cash verification memo"], ["Concurrent audit report"], False),
        ("CC-3", "Rectification of earlier observations", "Follow up observations of earlier reports and record rectification.", "",
         "", ["Rectification status"], ["Concurrent audit report"], False),
    ]),
]

BUILTINS: list[tuple[str, str, str, list[tuple[str, str, list[P]]]]] = [
    ("statutory_company", "statutory", "Statutory audit - company", STATUTORY),
    ("tax_audit", "tax_audit", "Tax audit (3CA/3CB-3CD)", TAX_AUDIT),
    ("internal", "internal", "Internal audit", INTERNAL),
    ("secretarial", "secretarial", "Secretarial audit (MR-3)", SECRETARIAL),
    ("stock", "stock", "Stock audit", STOCK),
    ("bank_branch", "bank_branch", "Bank branch audit", BANK_BRANCH),
    ("concurrent", "concurrent", "Concurrent audit", CONCURRENT),
]


def _areas(areas: list[tuple[str, str, list[P]]]) -> list[ProgramArea]:
    out = []
    for i, (code, name, procs) in enumerate(areas):
        a = ProgramArea(code=code, name=name, sort_order=i)
        for j, (pc, obj, text, sa, assertion, ev, rep, smp) in enumerate(procs):
            a.procedures.append(ProgramProcedure(code=pc, objective=obj, procedure_text=text, sa_reference=sa[:40], assertion=assertion,
                                                 required_evidence=list(ev), reporting_items=list(rep), sampling_required=smp,
                                                 sort_order=j))
        out.append(a)
    return out


def sync_builtins(db: Session, tenant_id: str) -> int:
    """Idempotent. A built-in programme the firm does not have yet is added as v1 active; one whose built-in revision
    is newer than the firm's becomes a new draft version (the admin activates it). Returns the number of versions added."""
    added = 0
    for key, atype, name, areas in BUILTINS:
        rows = db.scalars(select(ProgramTemplate).where(ProgramTemplate.tenant_id == tenant_id, ProgramTemplate.audit_type == atype,
                                                        ProgramTemplate.name == name)).all()
        if rows and max(r.builtin_revision for r in rows) >= BUILTIN_REVISION:
            continue
        version = (max(r.version for r in rows) + 1) if rows else 1
        t = ProgramTemplate(tenant_id=tenant_id, audit_type=atype, name=name, version=version,
                            status="draft" if rows else "active", created_by="seed", builtin_key=key,
                            builtin_revision=BUILTIN_REVISION, standards_note=NOTE)
        t.areas = _areas(areas)
        db.add(t)
        added += 1
    if added:
        db.flush()
    return added


def has_any(db: Session, tenant_id: str) -> bool:
    return bool(db.scalar(select(func.count()).select_from(ProgramTemplate).where(ProgramTemplate.tenant_id == tenant_id)))
