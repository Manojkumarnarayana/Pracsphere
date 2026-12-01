# PracCash acceptance

Sub-app: `apps/cash` · API: `backend/app/api/cash.py` (`/api/v1/cash`) · Spec: `spec/APP-04-CASH.md` · Known gaps: `spec/11` rows `GAP-CSH-*`
Tests: `backend/tests/acceptance/test_acc_cash.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `cash`)

**Proposed status (gap1 P2-09, 2026-11-04): `accepted with known gaps`** · Sai sign-off: _pending_

Why: the cash book posts every receipt and payment to the cash ledger and shows the ledger's balance, negative cash is refused, and a physical count
measures the shortage against the ledger and its adjustment brings the books to the counted cash. A client retry can duplicate an entry, and imprest,
advances and two-sided transfers are not built.

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` (test fixture `books`: maker and checker hold every permission, `nogrant` none).

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-CSH-01 | Cash book entries post to the cash ledger | Receipt 5,000 (services income 4100) and payment 1,250.75 (office 6900) each get a journal; cash book balance = GL cash in hand (1210) = 3,749.25; both listed | `test_acc_csh_01_cash_book_entries_post_to_cash_ledger` | pass |
| ACC-CSH-02 | Negative cash refused | Payment of 1 from an empty account that forbids negative cash: 409, nothing posted (1210 stays 0) | `test_acc_csh_02_negative_cash_is_refused` | pass |
| ACC-CSH-03 | Count difference measured and adjusted | Ledger 2,000, counted 1,950: expected taken from the ledger (the client's 999,999 ignored), variance -50; adjustment to the cash ledger itself 409; adjustment to office expenses brings 1210 to 1,950 and 6900 to 50; a count with no variance cannot be adjusted (409) | `test_acc_csh_03_count_variance_adjusts_ledger_to_counted` | pass |
| ACC-CSH-04 | Access control | Person without a grant 403 on the account list and on a new entry | `test_acc_csh_04_access_denied_without_grant` | pass |

## Known gaps (do not block the outcomes claimed)

- `GAP-CSH-01` (H): no client idempotency key on cash transactions; a client retry can post a second entry (CSH-3).
- `GAP-CSH-02` (M): transfers are one-sided; no imprest float or employee advances (CSH-4..6).
- CSH-7: the person who counted can adjust the variance; the review by a different user that the spec asks for (maker-checker) is not built.
  New gap proposed for `spec/11` (GAP-CSH-04).
- CSH-8/9: no evidence threshold for payments and no void with reversal of a posted cash entry.
- Suite-wide release-blocking rows: `GAP-ACC-07`, `GAP-AUD-01`, `GAP-OPS-01`.

## Not covered

- Cash receipts raised from PracBilling (the billing receipt tests use the bank ledger); the cash account set-up wizard (FU2-09 tests).
