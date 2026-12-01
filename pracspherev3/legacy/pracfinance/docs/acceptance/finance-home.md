# Finance Home acceptance

Sub-app: `apps/finance-home` · API: `backend/app/api/finance_home.py` (`/api/v1/finance-home`), KPIs from `/api/v1/pulse/dashboard` · Spec: `spec/APP-01-FINANCE-HOME.md` · Known gaps: `spec/11` rows `GAP-HOME-*`
Tests: `backend/tests/acceptance/test_acc_finance_home.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `finance-home`)

**Proposed status (gap1 P2-09, 2026-11-04): `accepted with known gaps`** · Sai sign-off: _pending_

Why: the launcher's figures, approval queue, close progress and setup gaps reflect the books and respect maker-checker and access; open items are
presentation and convenience (audit log screen, per-section freshness, notification centre, preferences), not wrong figures.

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` (test fixture `books`: maker and checker hold every permission, `nogrant` none).

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-HOME-01 | KPIs reflect the books | Dashboard revenue 1,00,000, expenses 30,000, net profit 70,000, cash 5,70,000; assets = liabilities + equity (equity includes the year's profit) | `test_acc_finance_home_01_kpis_reflect_the_books` | pass |
| ACC-HOME-02 | Approval queue follows maker-checker | A submitted journal draft is not in the preparer's pending approvals, is in the checker's (work queue count >= 1), and leaves the queue once approved | `test_acc_finance_home_02_approval_queue_follows_maker_checker` | pass |
| ACC-HOME-03 | Close progress counts the run | Names last month (ended, not closed); before a run 0 steps; after preparing, steps total = checklist length, done = clear items, next steps listed | `test_acc_finance_home_03_close_progress_counts_the_run` | pass |
| ACC-HOME-04 | Setup gaps with links, dismiss with reason | Open gaps each link to a suite screen; dismiss with a 2-character reason 422; with a reason -> `dismissed` and open count - 1; undismiss -> `gap` again | `test_acc_finance_home_04_setup_gaps_link_and_dismiss_with_reason` | pass |
| ACC-HOME-05 | Access | No-grant person: summary 403, dashboard figures 403 | `test_acc_finance_home_05_access_is_denied_without_a_grant` | pass |

## Known gaps (do not block the outcomes claimed)

- `GAP-HOME-02`, `GAP-HOME-11`, `GAP-HOME-12`: recent activity shows 8 events, no audit log screen, names not ids, labels in the page.
- `GAP-HOME-04`, `GAP-HOME-17`: receivables/payables shown as open documents and as ledger balances side by side; as-of fallback.
- `GAP-HOME-05` to `10`, `GAP-HOME-13` to `16`, `GAP-HOME-18`: per-section freshness, severity bands as settings, notification centre, preferences
  API, ages for queues, invoice search endpoint, dark mode, ESLint, books start date, self-service display name.

## Blocking gaps (only for `not ready`)

- None for the outcomes above.

## Not covered

- Import exceptions and bank coverage cards (need PracConnect / PracBank data), the command palette, PracAuth hosted sign-in.
