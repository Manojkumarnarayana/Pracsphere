"""The year's audit file: a checklist of what the auditor needs, done in any order (root Hard Rule 3), with workings
and confirmations attached to each item. A standard list for a small private company can be loaded and changed."""
from __future__ import annotations

STANDARD: tuple[tuple[str, str, str], ...] = (
    ("Books", "Day Book, ledgers and trial balance for the year", "Export from the books; trial balance agrees with the financial statements."),
    ("Books", "Opening balances agree with last year's audited balance sheet", ""),
    ("Bank", "Bank statements for the whole year, every account", ""),
    ("Bank", "Bank reconciliation statement at the year end", "Book balance against the bank statement; items outstanding listed."),
    ("Bank", "Bank balance confirmation / certificate at the year end", ""),
    ("Bank", "Supporting document for every bank receipt and payment", "Bank e-receipts or advices attached to the vouchers (voucher file)."),
    ("Revenue", "Sales invoices for all revenue booked", "Invoice, agreement or work order and proof of delivery for each customer."),
    ("Revenue", "Receipts matched to invoices; outstanding at the year end confirmed", ""),
    ("Payroll", "Payroll register / salary statements for every month", ""),
    ("Payroll", "EPFO returns (ECR), challans and payment receipts", "Payroll and PF register agrees with the salary and PF journals."),
    ("Payroll", "Employee PF paid after the due date: disallowance u/s 36(1)(va)", ""),
    ("Payroll", "Interest u/s 7Q and damages u/s 14B on late PF: working", ""),
    ("Payroll", "Bonus / ex-gratia: approval and acknowledgement", ""),
    ("Expenses", "Provisions at the year end (audit fee and others) with basis", ""),
    ("Expenses", "Supporting bills for expenses above the materiality limit", ""),
    ("Taxes", "Income-tax computation for the year", ""),
    ("Taxes", "Deferred tax working (AS 22)", ""),
    ("Taxes", "TDS / TCS: deductions, deposits and returns reconciled", ""),
    ("Taxes", "GST returns filed and reconciled with the books", ""),
    ("Statutory", "Statutory registers, minutes and filings (ADT-1, AOC-4, MGT-7)", ""),
    ("Statutory", "Directors' disclosures (DIR-8, MBP-1) and related parties", ""),
    ("Statements", "Balance sheet, profit and loss and notes (Schedule III)", ""),
    ("Statements", "Management representation letter", ""),
    ("Statements", "Audit queries closed", ""),
)
STATUSES = ("open", "query", "done", "na")
