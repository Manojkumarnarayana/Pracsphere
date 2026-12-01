# PracFinancials acceptance

Sub-app: `apps/financials` · API: `backend/app/api/financials.py` (`/api/v1/financials`) · Spec: no APP spec; scope in `spec/11` (PracFinancials row) · Known gaps: `spec/11` rows `GAP-FIN-01` to `06`
Tests: `backend/tests/acceptance/test_acc_financials.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `financials`)

**Proposed status (gap1 P2-09, 2026-11-04): `accepted with known gaps`** · Sai sign-off: _pending_

Why: statements built from the PracFinance ledger tie to its trial balance, versions are append-only and finalising supersedes; but the person who
saved a version can also finalise it (GAP-FIN-04, a Rule 3 maker-checker gap) unless `PRACFINANCE_ENFORCE_MAKER_CHECKER=true` (built in this batch,
default off, ACC-P209-04), and there is no cash flow statement or Ind AS layout (GAP-FIN-01). Sai may prefer `not ready` until the switch is on live.

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` (test fixture `books`: maker and checker hold every permission, `nogrant` none). Books: capital
5,00,000 into the bank, services 1,00,000 on an advance account, rent 30,000.

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-FIN-01 | Ledger feeds the statements | Ledger source: difference 0.00, debit = credit = 6,18,000 = PracLedger closing debits; every account has a Schedule III head | `test_acc_financials_01_ledger_trial_balance_feeds_the_statements` | pass |
| ACC-FIN-02 | Statements tie to the TB | Computed: balanced, 0 errors, balance sheet difference 0; revenue 1,00,000, profit before tax 70,000 (= income - expenses in the ledger); total assets 5,88,000 = total equity and liabilities | `test_acc_financials_02_balance_sheet_and_profit_tie_to_the_trial_balance` | pass |
| ACC-FIN-03 | Versions are numbered, append-only; finalising supersedes | v1 has a 64-character SHA-256; v1 finalised, v2 saved and finalised -> {2: final, 1: superseded}; UPDATE of a stored version refused by the DB trigger ("append-only") | `test_acc_financials_03_versions_are_numbered_append_only_and_finalising_supersedes` | pass |
| ACC-FIN-04 | Wrong statements cannot be finalised | A version with an unmapped ledger saves but finalise answers 422 `statements_have_errors` | `test_acc_financials_04_unbalanced_statements_cannot_be_finalised` | pass |
| ACC-FIN-05 | Maker-checker on finalising | The person who saved a version gets 403 `self_approval_forbidden` | `test_acc_financials_05_preparer_cannot_finalise_own_version` | fail (xfail, GAP-FIN-04: answered 200, version finalised) |
| ACC-FIN-06 | Access | No-grant person: packs list and ledger source 403 | `test_acc_financials_06_access_is_denied_without_a_grant` | pass |

## Known gaps (do not block the outcomes claimed)

- `GAP-FIN-04`: partly closed (gap1 P2-09): with `PRACFINANCE_ENFORCE_MAKER_CHECKER=true` the person who saved a version gets 403
  `self_approval_forbidden` and another person finalises it (`tests/acceptance/test_acc_p209_controls.py::test_acc_p209_04_...`). The switch is off by
  default because it changes how a one-person firm finalises today (Sai, S2); with it off ACC-FIN-05 stays `xfail`.
- `GAP-FIN-01`: Schedule III Division I only; no cash flow statement (AS 3), no Ind AS, no consolidation.
- `GAP-FIN-02`: the tax computation is a working, not a return.
- `GAP-FIN-03`: the Tally source has no closing stock ledger balance.
- `GAP-FIN-05`, `GAP-FIN-06`: test depth, Excel export structure.

## Blocking gaps (only for `not ready`)

- None proposed; see GAP-FIN-04 above.

## Not covered

- The Tally source (needs the local Tally database), Excel upload, Company Master fill and the live-formula Excel export (covered by `tests/test_financials_api_integration.py`, not re-run here).
