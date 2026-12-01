# PracTax acceptance

Sub-app: `apps/tax` · API: `backend/app/api/tax.py` (`/api/v1/tax`) · Spec: `spec/APP-10-TAX.md` · Known gaps: `spec/11` rows `GAP-TAX-01..02` (and new `GAP-TAX-03`)
Tests: `backend/tests/acceptance/test_acc_tax.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `tax`)

**Proposed status (gap1 P2-09, 2026-11-04): `not ready`** · Sai sign-off: _pending_

Why: PracTax keeps tax codes and builds workpapers from posted invoices and bills, but computes no GST or TDS itself (GAP-TAX-01, high), could not mark a
workpaper "ready" (GAP-TAX-02, closed by migration 190 in this batch), and a workpaper reconciles to one control account while PracBilling posts intra-state GST to separate CGST and SGST
accounts, so an ordinary intra-state month never ties (GAP-TAX-03, new). GST work runs in PracAutoMate and PracGST today.

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` (test fixture `books`: maker and checker hold every permission, `nogrant` none).

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-TAX-01 | Tax codes point at the right kind of control account | an output code with a liability account and an input code with an asset account are saved; the wrong pairs are refused (409) | `test_acc_tax_01_tax_codes_with_correct_control_accounts` | pass |
| ACC-TAX-02 | Taxed transactions come from posted documents only | one posted invoice of 10,000 + 18 %: one output row, taxable 10,000, tax 1,800; a draft in the same month is not listed | `test_acc_tax_02_taxed_transactions_come_from_posted_documents` | pass |
| ACC-TAX-03 | A workpaper totals the period's tax and ties to its control account | inter-state month (IGST 1,800 to one account): output 1,800, input 0, net 1,800, control balance 1,800, difference 0, status draft | `test_acc_tax_03_workpaper_output_tax_matches_documents` | pass |
| ACC-TAX-04 | An intra-state month ties to the ledger | CGST 900 + SGST 900: difference 0 | `test_acc_tax_04_intra_state_workpaper_ties_to_the_ledger` | fail (GAP-TAX-03), `xfail strict` |
| ACC-TAX-05 | A reconciled workpaper is marked ready for export (internal state) | PATCH export status `ready` answers 200 | `test_acc_tax_05_workpaper_marked_ready` | pass after migration 190 (GAP-TAX-02 fixed; failed before with the DB CHECK) |
| ACC-TAX-06 | Only people with access see or change workpapers | no grant: 403; another organisation cannot list the company's workpapers or change a workpaper's status (403) | `test_acc_tax_06_access_refused_without_grant_and_across_organisations` | pass after fix (D-TAX-1) |

Defect fixed in this batch: **D-TAX-1** `PATCH /api/v1/tax/workpapers/{id}/export-status` accepted a workpaper id of another organisation (the path id
was not resolved to its company, so a caller scoped to their own company changed someone else's workpaper). `backend/app/core/authorization_enforcement.py`
now scopes `tax/workpapers/{id}` to the workpaper's company (403 `entity_scope_mismatch`).

## Known gaps (do not block the outcomes claimed)

- The screen offers "Ready" only when the difference is zero; the API does not enforce it.
- Rule versions on a workpaper are free text; statutory content is unverified until a professional signs it off.

## Blocking gaps (only for `not ready`)

- `GAP-TAX-01`: no GST component or TDS computation; tax codes are not used by Billing, Payables or Expenses documents.
- `GAP-TAX-02`: closed 2026-11-04 (gap1 P2-09): migration `190_p209_invoice_approval_required.sql` adds `ready` to the CHECK on
  `tax_workpapers.export_status`; ACC-TAX-05 passes.
- `GAP-TAX-03` (new 2026-11-04, gap1 P2-09): a workpaper reconciles to a single control account; with split CGST / SGST / IGST accounts (PracBilling's
  normal set-up) only an all-IGST month ties. A workpaper needs a set of control accounts.

## Not covered

- Filing anything with a tax authority (never done by PracFinance), GSTR reconciliation (PracAutoMate / PracGST), TDS.
