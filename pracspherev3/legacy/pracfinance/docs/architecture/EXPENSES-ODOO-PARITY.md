# PracExpenses: Odoo Expenses parity (2026-11-16)

Sai asked for Odoo Expenses to be brought into PracExpenses. Spec: `spec/APP-07-EXPENSES.md` section 12. Migration 194 (`194_expenses_odoo_parity.sql`,
rollback in `migrations/rollback/`).

## How Odoo was studied

On Odoo 20 (sv-and-associates.odoo.com, Expenses app) with test data entered through its own screens and API:

- employees Ravi Teja (no approver) and Lakshmi Prasanna (approver: the signed-in user);
- "Client lunch - Paradise Hyderabad", Meals, Rs 2,360 with 18% GST included (Rs 360): submitted with no approver, so Odoo approved it itself and made a
  draft purchase receipt (vendor = the employee, CGST 180 + SGST 180); confirmed and paid with the India "Pay" dialog (TDS and pay / TDS only / payment only);
- Lakshmi: cab Rs 850 (Travel), Airtel Rs 1,180 with 18% GST paid by company card, mileage 64 km at Rs 1/km, Diwali gifts Rs 5,000, team dinner Rs 3,000;
  all submitted; cab, Airtel and mileage approved in bulk from "Expenses to Process"; gifts refused with a reason; the dinner opened in "Split";
- the menus: My Expenses (tiles To Submit > Waiting Approval > Waiting Reimbursement), Expenses to Process (Status / Employee side panel), Reporting >
  Expenses Analysis (stacked bar by month and employee, pivot, list), Configuration > Settings (incoming e-mail alias, OCR digitisation, reimburse in
  payslip, expense card, employee expense journal, company payment methods) and Expense Products (cost per unit, reference, guideline, purchase taxes, limits
  per job position).

## What was built

| Area | Change |
|---|---|
| Data | `expense_categories`, `expense_employees`, `expense_settings`; Odoo fields on `expense_claims` and `expense_claim_lines` (APP-07 §12 table) |
| API | edit draft (`PUT /claims/{id}`), `/refuse`, `/reset`, `/split`; categories (+ `/categories/defaults`), employees, settings, `/people`. Permissions: `refuse` needs `expenses.approve`; category and employee ids scope the request to their company (`authorization_enforcement.resource_entity_scope`) |
| Rules | mileage / per-day = quantity x unit cost (server computes); GST included in the amount, `tax_amount = amount x rate / (100 + rate)`; `over_limit` flag from the category limit; approver copied from the employee; maker-checker kept for approve and refuse |
| Posting | Dr expense (net of GST when the category has an input-GST account) + Dr input GST / Cr employee payable; a company-card claim credits the company card account and is paid ("reimbursed", `company_card`) on posting |
| Screens | `apps/expenses`: My Expenses, To Process, To Reimburse, Policy Review, Analysis, Expense Categories, Employees & Approvers, Settings; the expense form with status bar, Split, Refuse, Approve-with-disposition and Pay dialogs. Tables use `src/components/GridTable.tsx` (DESIGN.md section 6 without antd) |

## Evidence

- `backend/tests/test_expenses_odoo_parity.py` (7 tests, in-memory SQLite with the real app and permission middleware; the journal handed to the ledger is
  captured, because the ledger engine runs on PostgreSQL only).
- UAT on a throwaway PostgreSQL 16 (all migrations 001-194 applied with `scripts.reset_dev_db --migrate --seed`, 194 re-run to prove it is re-runnable;
  API on 8051 in header mode): the Odoo scenario above replayed through the API by `uat-preparer` / `uat-approver`. Results: lunch GST 360, mileage 64 km x
  Rs 10 = 640, gifts flagged `over_limit` and refused, self-approval 403, dinner split 2,000 + 1,000 (the second a new submitted claim), four claims posted,
  Airtel straight to Paid, lunch reimbursed from HDFC. Journals: lunch Dr 5100 2,000 + Dr 1300 Input GST 360 / Cr 2300 2,360; reimbursement Dr 2300 / Cr
  1200 2,360; Airtel Dr 5100 1,000 + Dr 1300 180 / Cr 2310 Company card 1,180.
- Screens against that database (headless Chrome, no console errors): `docs/design-screens/expenses-2026-11-16/`. Header filter (`>2000`, status pick
  list), sort and the Excel download checked by script; the approver bulk-approved two claims from To Process.

## Not built

E-mail and OCR intake, payslip reimbursement, expense cards, stored receipt files (only name and SHA-256, computed in the browser: GAP-EXP-01), limits per
job position, TDS on payment, mileage rate history, void (GAP-EXP-02, GAP-EXP-03).
