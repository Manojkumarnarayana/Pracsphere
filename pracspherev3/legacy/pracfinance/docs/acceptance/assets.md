# PracAssets acceptance

Sub-app: `apps/assets` · API: `backend/app/api/assets.py` (`/api/v1/assets`) · Spec: `spec/APP-09-ASSETS.md` · Known gaps: `spec/11` rows `GAP-AST-01..16`
Tests: `backend/tests/acceptance/test_acc_assets.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `assets`)

**Proposed status (gap1 P2-09, 2026-11-04): `accepted with known gaps`** · Sai sign-off: _pending_

Why: capitalisation, depreciation (preview, then one posted journal per run), disposal with gain or loss, and the GL-against-register reconciliation all
hold on synthetic books. A depreciation run is posted by one person without a second-person approval (spec/11 summary "Run approval not built"), and the
reconciliation is a warning at close, not a gate (GAP-AST-15).

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` (test fixture `books`: maker and checker hold every permission, `nogrant` none).

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-AST-01 | An asset is capitalised into the register and the ledger | 1,20,000 funded from bank: status active, NBV = cost, tag `FA-PM-nnnn`, class asset account GL = 1,20,000, reconciliation agrees on every account | `test_acc_assets_01_capitalise_posts_cost_and_register_ties` | pass |
| ACC-AST-02 | Depreciation is previewed, then posted as one journal | the preview posts nothing (expense GL 0); post: one journal, accumulated depreciation = run total = expense GL = -(accumulated depreciation GL); NBV = cost - total; reconciliation agrees | `test_acc_assets_02_depreciation_run_preview_then_post` | pass |
| ACC-AST-03 | A period is never depreciated twice | posting the run again returns the same journal; a new preview of the posted period is refused (409); expense GL = one run | `test_acc_assets_03_a_period_is_never_depreciated_twice` | pass |
| ACC-AST-04 | A sale removes the asset with the right gain or loss | sold for 1,00,000: depreciation charged up to the disposal date; status disposed, NBV 0; asset and accumulated depreciation accounts 0; gain - loss = proceeds - NBV at disposal; reconciliation agrees | `test_acc_assets_04_disposal_books_gain_or_loss_and_clears_the_register` | pass |
| ACC-AST-05 | Only people with access see or change assets | no grant: 403; another organisation cannot read or dispose of the asset (403/404) | `test_acc_assets_05_access_refused_without_grant_and_across_organisations` | pass |

## FU7 asset tracking (2026-11-16)

On the AssetTiger test data (six assets AT-T001..006, two employees, one customer; `backend/tests/test_fu7_tracking_api.py`, PostgreSQL):

| ID | Outcome | Measurable check | Test | Result 2026-11-16 |
|---|---|---|---|---|
| ACC-AST-06 | Masters take only valid Indian details | duplicate site (case ignored), GSTIN of another state, 5-digit PIN, bad email: 422 | `test_tt_fu7_10_masters_validate_indian_fields` | pass |
| ACC-AST-07 | Tracking matches AssetTiger on the same data | dashboard on 16-11-2026: 5 active, ₹30,79,000 value, 5 purchases ₹30,79,000 in FY 2026-27 (AssetTiger: 5, ₹3,079,000, ₹3,079,000 / 5); check-out / lease / repair / sale states and alerts as entered | `test_tt_fu7_11_assettiger_test_data_end_to_end` | pass |
| ACC-AST-08 | Selling used capital goods shows the GST due | AC: credit ₹9,915.25, 3 quarters: ₹8,427.96 payable (> ₹7,200 on value); books disposal flagged | same | pass |
| ACC-AST-09 | Events and imports are all or nothing | a parent's check-in refused when a linked child cannot follow; a person import with 2 bad rows saves nothing | `test_tt_fu7_11_*`, `test_tt_fu7_12_*` | pass |
| ACC-AST-10 | Another company cannot read an asset's tracking | 403 / 404 | `test_tt_fu7_13_scope_other_company_cannot_read` | pass |

## Known gaps (do not block the outcomes claimed)

- `GAP-AST-18..22` (FU7): photos / documents, emails, replicate and asset custom fields, fund dates, GST figures into the books and returns.

- `GAP-AST-17` (new, P2-09): depreciation run approval is not built (spec/11 summary, APP-09): one person previews and posts; Rule 3 maker-checker would put a reviewer between them.
- `GAP-AST-15`: the close check `assets_gl_vs_register` is a warning, never blocking.
- `GAP-AST-03`: the income-tax book uses book cost (no s.43(1) adjustments); tax depreciation figures are unverified until a professional signs them off.
- `GAP-AST-06`, `-09`, `-10`: debit notes after depreciation, class-wide revaluation, depreciation on a partly disposed part.
- `GAP-AST-07`, `-11`, `-12`, `-13`, `-14`, `-16`: CWIP close/reopen, opening-import undo, CWIP suspended state, verification programmes, label formats,
  unregistered-balance links.

## Not covered

- Opening import (FU6-05), CWIP capitalisation (FU6-04), Schedule III / 3CD reports and labels (FU6-06): not re-proven here; they have their own
  `test_fu6_*` tests.
- WDV method, impairment, revaluation and transfers between locations.
