# PracExpenses acceptance

Sub-app: `apps/expenses` · API: `backend/app/api/expenses.py` (`/api/v1/expenses`) · Spec: `spec/APP-07-EXPENSES.md` · Known gaps: `spec/11` rows `GAP-EXP-*`
Tests: `backend/tests/acceptance/test_acc_expenses.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `expenses`)

**Proposed status (gap1 P2-09, 2026-11-04): `not ready`** · Sai sign-off: _pending_

Why: the money side works (claim, policy flags, second-person approval, posting, a reimbursement that clears the payable), but the receipt itself is not
kept (only a reference and a hash sent by the client) and a reviewer cannot reject a claim, so a claim's evidence and a refusal cannot be recorded.

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` (test fixture `books`: maker and checker hold every permission, `nogrant` none).

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-EXP-01 | Claim posted to expense and employee payable | Two lines 1,200.50 (travel 6200) + 799.50 (office 6900): total 2,000; after approval and posting: each expense account Dr its line, employee reimbursements payable (2400) Cr 2,000; journals balance | `test_acc_exp_01_claim_posts_expense_and_employee_payable` | pass |
| ACC-EXP-02 | Policy check flags the claim | Line without a receipt `missing_receipt`, repeated receipt hash `duplicate_receipt`; approval without a disposition 409; with a disposition approved and the disposition stored | `test_acc_exp_02_policy_flags_need_a_disposition` | pass |
| ACC-EXP-03 | Approval by a different person | Post before approval 409; claim creator's approve 403 `self_approval_forbidden`; checker approves, recorded as the checker (body name ignored) | `test_acc_exp_03_claim_needs_approval_by_another_person` | pass |
| ACC-EXP-04 | Reimbursement through the bank | Settlement to a ledger that is not a PracBank/PracCash account 409; reimbursement: status `reimbursed`, payable (2400) 0, bank (1200) Cr 2,500; a repeat posts nothing new (one reimbursement journal) | `test_acc_exp_04_reimbursement_clears_employee_payable` | pass |
| ACC-EXP-05 | Access control | Person without a grant 403 on list and create | `test_acc_exp_05_access_denied_without_grant` | pass |

## Known gaps (do not block the outcomes claimed)

- No mileage or per diem (EXP-5); two policy rules only (missing receipt, duplicate receipt).
- One disposition per claim, not per flag (EXP-2).
- The approver is checked against the creator only, not against the claimant (EXP-3).
- Suite-wide release-blocking rows: `GAP-ACC-07`, `GAP-AUD-01`, `GAP-OPS-01`.

## Blocking gaps (only for `not ready`)

- `GAP-EXP-01` (H): receipts are not uploaded or stored; the SHA-256 is sent by the client, so the duplicate-receipt check can be bypassed and no
  evidence is kept with the claim (EXP-4). Logged in `spec/11`.
- `GAP-EXP-02` (M): no reject or void; a refused claim stays `submitted` and a wrong posted claim cannot be withdrawn in PracExpenses. Logged in `spec/11`.

## Not covered

- Claims created from a document by PracAutoMate (PAM-052); reimbursements through PracHRMS payroll (`/api/int/reimbursements`); cost objects on lines.
