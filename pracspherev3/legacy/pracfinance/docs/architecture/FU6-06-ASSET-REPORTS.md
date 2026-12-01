# FU6-06 - Asset reports, CARO physical verification, tags and QR labels

Feature Upgrade 6, Part 06 (prompts/featureupgrade6/06-ASSET-REPORTS.md). Built 2026-10-23 on branch `fu6-assets-payables` (worktree `D:\pracspherev3-fu6`). Migrations 174-175.

## Why
PracAssets could post everything an asset goes through (Parts 03-05) but could not show it the way the accounts and the auditors need it: there was no Schedule III note on property, plant and equipment, intangibles and CWIP, no depreciation schedule per asset, no Form 3CD view of the tax book, no additions or disposals list, no record of physical verification for CARO 2020, and no way to tag an asset physically.

## What was built
| Item | What | Where |
| --- | --- | --- |
| Step 0 | Harness mode 03's stale check "CWIP project source waits for Part 04" now expects the option enabled (mode 03: 15 / 15) | `apps/assets/tests/screens.mock.cjs` |
| 6.1 | `GET /assets/reports/register?legal_entity_id&from&to[&format=xlsx]`. Per class: gross block (opening, additions, disposals / adjustments, revaluation, closing), depreciation / amortisation and impairment (opening, for the period, on disposals, impairment, closing), net block (closing, opening). Property, plant and equipment and intangible assets are separate sections with totals and a grand total. CWIP per project: opening, costs added, capitalised, closing and the ageing of the closing balance (< 1 y, 1-2, 2-3, > 3 y). Migration 174: `asset_classes.asset_nature` (`tangible` / `intangible`, backfilled intangible for the intangibles template or tax block; a new class defaults the same way; editable on the class form and drawer). Reports tab with a financial-year / custom range bar and Export | `modules/assets/reports.py`, `report_export.py`, `api/assets.py`, `apps/assets/src/features/reports/*`, `app/reports.ts` |
| 6.2 | `GET /reports/depreciation-schedule` (book, per asset, a column per POSTED run, the charge to a disposal date, withdrawn, impairment, closing), `/reports/tax-schedule` (per block for every financial year the range touches, from the FU6-03 engine: Form 3CD clause 18 columns, with the additions - date put to use, days in use, full / half rate - and the deductions behind each block), `/reports/additions` (assets capitalised in the range at original cost, source link, put-to-use date, the bill line's ITC category and capital goods flag), `/reports/disposals` (full and partial: cost and depreciation out, carrying amount, proceeds, gain / loss, journal). Each with `format=xlsx` | `reports.py`, `report_export.py`, `tax_book.py` (`tax_cost`, `is_tax_addition` shared), `features/reports/ScheduleViews.tsx` |
| 6.3 | Migration 175: `asset_verifications` (verified_on, verified_by, location_found, condition, discrepancy, note, recorded_by) and `asset_settings.verification_cycle_days`. `POST /assets/{id}/verifications`, `GET /assets/{id}/verifications`, `GET /reports/verification?as_of&class_id&location&only=overdue|discrepancy|never[&format=xlsx]`. Verify on the asset card; Verification tab with summary, filters, cycle setting and Export | `modules/assets/verification.py`, `features/verification/VerificationTab.tsx`, `features/register/AssetCard.tsx`, `app/verification.ts` |
| 6.4 | `qrcode@1.5.4` in `apps/assets` (pinned exact; lockfile updated). Labels tab: filter by class / location, tick assets (or all shown), preview, "start at label" for a partly used sheet, Print. A4 sheet, 3 x 8 labels of 70 x 37.125 mm, each with tag, name, class and a QR code of `<PracAssets address>?asset=<id>`; only the sheet prints. Opening that address shows the asset's card | `app/labels.ts`, `features/labels/LabelsTab.tsx`, `src/qrcode.d.ts`, `App.tsx`, `styles/index.css` |

### How the register is rebuilt (6.1, also used by 6.2)
| Figure | From |
| --- | --- |
| Enters the register | capitalisation date (the day the cost reached the class asset account: capitalisation journal, supplier bill journal or CWIP capitalisation) at the original cost = today's cost less revaluations, debit-note adjustments and partial disposals; an opening import on its `opening_as_of` with `opening_accumulated_depreciation` |
| Depreciation | posted `depreciation_entries` (dated the run's period end) + the `depreciation` event a full disposal's journal carries (charge to the disposal date) |
| Disposals / adjustments | `asset_events` `disposal`, `partial_disposal` (cost, accumulated depreciation, impairment out), `cost_adjustment` (debit notes) |
| Revaluation | `revaluation` events' cost change |
| Impairment | `impairment` / `impairment_reversal` events |

Opening + additions + movements = closing per asset, so per class and section. A pre-migration-178 full disposal (no signed changes) takes out what the asset carried on its disposal date. An asset whose register row differs from the sum of its history is listed as a warning (the report uses the history).

## Decisions (delegated, small)
1. **Tangible / intangible is a class column** (`asset_nature`, migration 174), not derived from the tax block: software is intangible in the books but sits in the 40% computers block. Backfill and the default for new classes: intangible for the intangibles template or block.
2. **Every report figure comes from posted data** (above), never from the depreciation engine; the register therefore ties to the GL (TT-FU6-06-01 checks the class asset accounts, the shared accumulated depreciation account and the CWIP account).
3. **Pending-capitalisation assets are in the gross block** (their cost is in the class asset account, FU6-03 decision 6); a note says how many and how much.
4. **An opening import taken on inside the range is shown in the opening columns** with a note (balances brought forward, not additions); additions never include imports.
5. **CWIP ageing is FIFO**: capitalisations and debit notes take the oldest costs first; a cost is dated by its journal's effective date; age buckets are whole years back from the range end. Every project is "in progress" (no suspended state: GAP-AST-12).
6. **Date range**: `from` / `to` (inclusive), the financial year of today by default; only one given = the rest of that financial year; reversed = 422. The tax schedule covers every financial year the range touches. Verification uses `as_of` (today by default) instead of a range.
7. **xlsx = `?format=xlsx` on the same route**, one workbook per report, values (not formulas), in the `financials/export.py` style (its `Sheet` helper and styles are reused). File name `pracassets-<report>-<from>-<to>.xlsx`.
8. **Report routes have no `response_model`** (nested dicts with money as strings); the shapes are typed in `apps/assets/src/app/types.ts`.
9. **The book schedule's columns are the posted runs in the range** (normally one per month); "cost" is what the asset carried before any disposal in the range.
10. **Additions' ITC flag** is the supplier bill line's `itc_category` (`capital_goods` = Yes); other sources show "-" (no single bill line: CWIP, payment, journal, manual).
11. **Verification**: `verified_by` is a name (the verifier may be an outside auditor); the signed-in user is `recorded_by`. Due = one cycle after the last verification, or after the put-to-use (else capitalisation) date when never verified; overdue = as-of after the due day. A discrepancy is the verifier's text or "Not found at verification" (filled in automatically for that condition); a location found that differs from the register (case and spacing ignored) is flagged too. Not allowed in the future, before acquisition, or on a draft / disposed asset. Recording needs `assets.manage` (the default for a POST; it never posts) and no open period.
12. **Cycle**: `DEFAULT_VERIFICATION_CYCLE_DAYS = 365` (named constant, `verification.py`); `asset_settings.verification_cycle_days` 1-1830 overrides it; `PUT /settings` with `reset_verification_cycle` clears it.
13. **QR content**: absolute URL of PracAssets (`suiteUrl('assets')` on the page's origin) + `?asset=<id>`, nothing else. Error correction M. Drawn as one SVG path from `qrcode.create()` (no canvas, crisp at print). A 2-line `src/qrcode.d.ts` declares the API used, instead of adding `@types/qrcode` (a second dependency).
14. **Label sheet**: 3 x 8 on A4 with no page margin (70 x 37.125 mm cells), "start at label" skips used positions on the first sheet; the printable copy is a portal outside `#root` and `@media print` hides `#root`.
15. **Verification and Labels are their own tabs** (Reports holds the five range reports); the asset card carries Verify.
16. **Mocked harness mode 06** holds the checks and screenshots of all four items (the harness file is shared, so it went into the 6.4 commit with the screenshots).

## At the FU5 merge
- No new journals: every FU6-06 route is read only, and verification posts nothing; nothing needs `assert_module_open` or FU5's module-period enforcement.
- FU5 Part 02's close check `assets_gl_vs_register` (FU6 Part 07) can call `reports.load_book` / `position` for the register figures at a period end: they are the posted history, the same basis this register ties to the GL with.
- `check_migrations.py` failed only on the deliberate 156 -> 170 gap at the time (closed at the FU5 merge: FU6's migrations renumbered 164-177); 174-175 follow 173.

## Tests
- Unit (no DB): `tests/test_fu6_06_reports.py` (6: movement adds up through every kind of change, full disposal and original cost, opening import and legacy disposal, CWIP movement and FIFO ageing, range defaults, register workbook), `tests/test_fu6_06_verification.py` (3).
- Technical (`pracfinance_fu6_test`): `test_fu6_06_register.py` (4: register ties to the GL with tangible / intangible and CWIP, scoping and viewer access, book schedule / disposals / tax schedule against the GL, additions from a posted bill with the ITC category), `test_fu6_06_verification.py` (1: recording rules, register, cycle, filters, xlsx, permissions, scoping).
- Regression: `test_fu6_03_assets.py`, `test_fu6_05_lifecycle.py`, `test_fu6_05_run_preview.py` (17), `test_fu6_04_asset_lines.py`, `test_fu6_04_cwip.py`, `test_fu6_05_import.py` (7); legacy suite 577 passed, 56 failed (the known 53 + 3 Pulse failures).
- Frontend: vitest `apps/assets` 39 (new `reports.test.ts` 4, `verification.test.ts` 3, `labels.test.ts` 4); `pnpm --filter @pracfinance/assets build`; mocked Playwright mode `06` (24 checks), modes 03 / 04 / 05 rerun (15 / 7 / 26).
- No linter in the repository (not added).

## Manual check
1. Reports > Fixed asset register: FY selected; compare each class's closing gross with the class asset account in PracLedger; Export .xlsx opens with Register and CWIP sheets.
2. Classes > Edit a software class: Register section "Intangible assets"; it moves to the intangibles section.
3. Reports > Tax depreciation (3CD): open a block's additions and deductions; Disposals shows a partial sale with its percentage.
4. Open an asset's card > Verify: change the location found, choose Damaged, Save. Verification tab: the asset shows the discrepancy; Show "Overdue"; set the cycle to 90 days.
5. Labels: tick assets, Start at label 5, Print (only the sheet prints). Scan a label with a phone signed in to PracFinance: the asset's card opens.

Screenshots: `docs/architecture/fu6-screens/06-register-1440.png`, `06-labels-1440.png`, `06-verification-1440.png`.
