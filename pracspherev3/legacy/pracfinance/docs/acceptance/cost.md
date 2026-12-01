# PracCost acceptance

Sub-app: `apps/cost` · API: `backend/app/api/cost*.py` (`/api/v1/cost`) · Spec: `spec/APP-11-COST.md`, `docs/architecture/PRACCOST-ACCEPTANCE.md` · Known gaps: `spec/11` rows `GAP-CST-01..10`
Tests: `backend/tests/acceptance/test_acc_cost.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `cost`)

**Proposed status (gap1 P2-09, 2026-11-04): `accepted with known gaps`** · Sai sign-off: _pending_

Why: an overhead pool is allocated by an approved driver, reviewed by a second person, published once, and the cost centres' share equals the ledger
cost in the profitability report. The first calculation of a fresh company failed (defect D-CST-1, fixed here). Live Tally costing is unverified
(GAP-CST-09) and stays switched off.

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` (test fixture `books`: maker and checker hold every permission, `nogrant` none). The calculation runs on
the job queue; the tests run one pass of the job runner restricted to `cost.allocation.calculate` in place of the worker.

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-CST-01 | Overhead is allocated in proportion to an approved driver | rent 10,000 in the ledger, area 600 / 400: run calculated, pool total 10,000 = allocated total, 6,000 / 4,000, no blocking exception | `test_acc_cost_01_pool_allocated_in_driver_proportion` | pass after fix (D-CST-1) |
| ACC-CST-02 | A second person reviews a run before it is published | the requester's review: 403 `self_approval_forbidden`; the checker reviews (recorded); the run is published | `test_acc_cost_02_review_needs_a_second_person_then_publish` | pass |
| ACC-CST-03 | A cost is never allocated twice | after publishing, a second pool over the same rent account calculates pool total 0 | `test_acc_cost_03_cost_is_never_allocated_twice` | pass |
| ACC-CST-04 | Profitability shows the published overhead | report by cost centre: CC-OPS 6,000, CC-SALES 4,000 (together the ledger rent) | `test_acc_cost_04_profitability_shows_the_published_overhead` | pass |
| ACC-CST-05 | Only people with access see or review runs | no grant: 403; another organisation cannot read or review the run (403/404) | `test_acc_cost_05_access_refused_without_grant_and_across_organisations` | pass |

Defect fixed in this batch: **D-CST-1** `ensure_system_buckets` (`backend/app/modules/cost/elements.py`) committed the session; inside the allocation
worker's savepoint that closed the transaction, so the calculation of a company that had never opened Cost Elements always failed (`InvalidRequestError`,
job retried three times, run left in draft). It now flushes when called inside a nested transaction and commits as before otherwise.

## Known gaps (do not block the outcomes claimed)

- PracCost has its own review setting (`cost_assignment_settings.prevent_self_approval`, default true) that an admin can switch off per company: the same
  Rule 3 question as the other self-approval settings (see `docs/acceptance/README.md`).
- `GAP-CST-09`: live TallyPrime costing read not verified; entry-level Tally costing stays off per company.
- `GAP-CST-02`, `-07`: profitability limits (revenue side partial, no FX).
- `GAP-CST-08`: costing close and module period close are independent locks (decided 2026-10-25).
- `GAP-CST-03..06`, `-10`: foundation, lineage and Cost Mapper limits; lot landed cost not yet a source.

## Not covered

- The Cost Mapper assignment review, cost sheets, the legacy `/allocation-pools` endpoints and multi-stage pools (own tests `test_cost_*.py`, browser
  acceptance in `docs/architecture/PRACCOST-ACCEPTANCE.md`).
