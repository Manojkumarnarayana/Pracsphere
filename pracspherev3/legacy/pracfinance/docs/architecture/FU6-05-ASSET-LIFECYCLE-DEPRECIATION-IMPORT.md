# FU6-05 - Depreciation run preview, asset lifecycle, opening import

Feature Upgrade 6, Part 05 (prompts/featureupgrade6/05-ASSET-LIFECYCLE-DEPRECIATION-IMPORT.md). Built 2026-10-23 on branch `fu6-assets-payables` (worktree `D:\pracspherev3-fu6`). Migrations 171-173.

## Why
A depreciation run posted the moment it was asked for, so nobody saw the figures first. Disposal was all-or-nothing, always a "sale" to an asset account, and ignored the depreciation between the last run and the disposal date; there was no revaluation and no way to take an impairment back. Companies moving onto PracAssets had to key existing assets one by one, and every one posted a capitalisation journal on top of balances that were already in the ledger.

## What was built
| Item | What | Where |
| --- | --- | --- |
| 5.1 | Migration 171: `depreciation_runs.status` (`preview` / `posted`, existing rows posted), `book` (`BOOK`), `preview_json`, `previewed_by/at`, `posted_by/at`. UNIQUE(entity, period_end) is kept: a period has one row, a preview until posted. `POST /assets/depreciation-runs/preview` computes every active / impaired asset with the FU6-03 engine and stores lines (opening NBV, depreciation, closing NBV, dates charged), class and account-pair totals and warnings (no put-to-use date, fully depreciated, already charged, months caught up, life ends, pending assets); it posts nothing. `GET /depreciation-runs/{id}`. `POST /depreciation-runs/{id}/post` re-computes, refuses (409) when anything differs from the preview, checks `assert_module_open(..., 'ASSETS')` and posts ONE journal `assets.depreciation_run` grouped per account pair (same key as before); idempotent. The old `POST /depreciation-runs` = preview + post in one call. A run id scopes the request (another company's id is refused). Depreciation tab: period select, Preview, table, class totals, warnings, Post; runs list with status | `modules/assets/runs.py`, `api/assets.py`, `apps/assets/src/features/depreciation/DepreciationTab.tsx`, `app/runs.ts` |
| 5.2 | Migration 172: `asset_events.cost_change / accumulated_change / impairment_change / detail_json`; `assets.disposal_kind`, `revaluation_reserve`, `revaluation_loss_pl`, `revaluation_cost_change`, `disposed_cost`; `asset_settings.revaluation_enabled`. `modules/assets/lifecycle.py`: transfer (location / custodian; no journal), dispose with `kind` sale / scrap / write_off and `portion_amount` or `portion_pct` (partial: proportional accumulated depreciation, impairment, residual; asset stays in use), full disposal charges depreciation to the disposal date in the same journal, revaluation (`POST /{id}/revalue`), impairment as before and its reversal (`POST /{id}/impairment-reversal`). Every action: ASSETS module check, refused when dated before posted depreciation, one `assets.*` journal, an event with the signed changes and the journal. Tax book: sale proceeds from disposal events (partial ones too), additions at the original cost. Lifecycle drawer with the booking shown before Confirm | `lifecycle.py`, `tax_book.py`, `service.py` (delegates), `features/register/LifecycleDrawer.tsx`, `app/lifecycle.ts` |
| 5.3 | Migration 173: `asset_import_batches` (UNIQUE entity + sha-256). `modules/assets/opening_import.py`: `GET /import/template` (.xlsx: Assets sheet with the 13 columns, Instructions sheet with the company's classes and the tax blocks), `POST /import/preview` (multipart; every row validated; GL tie-out per class account; writes nothing), `POST /import/commit` (assets `source_kind='opening_import'`, `opening_accumulated_depreciation`, `opening_as_of`, **no journal**; tax WDVs added to `tax_block_openings`; idempotent by file hash; 422 while any row has an error), `GET /import/batches`. Opening import tab: download, upload, preview grid with row errors and warnings, tie-out panel, Commit disabled while errors remain | `opening_import.py`, `features/import/ImportTab.tsx`, `app/importing.ts` |

### Lifecycle postings (one journal each, source type `assets.*`)
| Event | Debit | Credit | Key |
| --- | --- | --- | --- |
| Depreciation run (posted from its preview) | depreciation expense per pair | accumulated depreciation per pair | `asset-depreciation:{entity}:{period_end}` |
| Full disposal (sale / scrap / write-off) | depreciation to the disposal date; proceeds; accumulated depreciation + impairment; loss | accumulated (stub); asset cost; gain | `asset-disposal:{asset}` |
| Partial disposal (fraction f) | proceeds; (accumulated + impairment) x f; loss | asset cost x f; gain | `asset-partial-disposal:{event}` |
| Revaluation up (D) | asset D | class gain account (reverses earlier revaluation losses), then the `revaluation_reserve` role account | `asset-revaluation:{event}` |
| Revaluation down (D) | this asset's reserve first, then the class loss account | asset D | `asset-revaluation:{event}` |
| Impairment | impairment expense | accumulated depreciation | `asset-impairment:{asset}:{date}` (as before) |
| Impairment reversal | accumulated depreciation | the chosen income / expense account | `asset-impairment-reversal:{event}` |
| Opening import | none | none | the balances are already in the GL |

## Decisions (delegated, small)
1. **One run row per period**, preview re-used and turned into the posted run, so UNIQUE(entity, period_end) stays and no constraint is relaxed. A second preview replaces the first; a preview of a posted period is 409.
2. **Preview and post both need `assets.post`** (the existing route permission of `/depreciation-runs`); reading a run is `assets.view`.
3. **Preview also checks the ASSETS module period** (00-CONTEXT: "draft create/edit, preview, post"), so a closed month refuses the preview as well as the post.
4. **"Differs from the preview"** = any asset's charge (or the total) differs to the paisa; the 409 names up to five assets. Opening NBVs are not compared (only what would post).
5. **No approval step**: the prompt asks preview -> post; AST-4's optional approval stays open (GAP-AST-02).
6. **Warnings list pending assets** (not in the lines) and assets with nothing to charge are lines with 0 (hidden behind a toggle in the UI).
7. **Full disposal charges the stub depreciation** from the day after the last charge to the disposal date inside the disposal journal (AS 10 / AST-6 "after depreciation to the disposal date"); a partial disposal does not (the next run charges what is left from where the asset was charged to; the disposed part's stub is in its gain / loss: GAP-AST-10).
8. **Actions dated before the last posted depreciation are refused** (422): that depreciation was computed on the old figures.
9. **Write-off = no proceeds** (a validation error otherwise) and no proceeds account; scrap may have proceeds; the proceeds account must be an asset account of the company, as before.
10. **Partial disposal** by cost amount or %: fraction = cost disposed / cost (10 decimals); accumulated depreciation, impairment, residual and the revaluation cost change shrink by the fraction; 100% = a full disposal.
11. **Revaluation** is per asset, off by default (`asset_settings.revaluation_enabled`, set from the drawer). The reserve is the one account holding the `revaluation_reserve` role (or the one sent, which must hold it). P&L side uses the class's gain / loss accounts. Downward revaluation caps the residual at the new carrying amount. WDV keeps the rate of the cost without revaluations (`revaluation_cost_change`); SLM re-spreads the revalued carrying amount over the life left.
12. **Impairment reversal** is capped at the impairment booked (AS 28's "carrying amount had no impairment been recognised" cap is not computed: GAP-AST-10); a pending or draft asset cannot be impaired (it was allowed before; it is not in use).
13. **Tax book**: sales come from `disposal` / `partial_disposal` events (old disposals without an event still use `disposal_proceeds`); the addition is the original cost (current cost - revaluation change + cost taken out by partial disposals).
14. **Import**: the class column takes a class code or a class's template key; blank tag = `FA-<class>-NNNN` generated after the rows with given tags are created (so it never takes one); blank residual % = the class's; blank tax block = the class's; dates YYYY-MM-DD / DD-MM-YYYY / DD/MM/YYYY or Excel dates; at most 5 MB and 5,000 rows. Acquisition and capitalisation dates = the put-to-use date. Each asset gets an `opening_import` event (no journal).
15. **Tie-out** groups by account (classes sharing an accumulated depreciation account are one line), at the latest as-of date of the rows on that account; "already registered" = assets on that account not disposed and capitalised on or before that date, at their current figures. Cost accounts compare debit balances, accumulated depreciation accounts credit balances (+ impairment). A difference is shown, never blocking (the user decides).
16. **Tax WDV** of the rows is summed per block and added to `tax_block_openings` of the financial year after the as-of date (a warning when the as-of date is not 31 March); an existing opening is added to, not replaced (several files per company).
17. **The import never checks the module period**: it posts nothing and its as-of date is usually in a closed year.
18. **Import permissions**: template and batches `assets.view`; preview and commit `assets.manage` (no GL), entity from the query string (multipart bodies carry no JSON scope).
19. **Migrations split per item** (177 run, 178 lifecycle, 179 import) so each commit is self-contained.

## At the FU5 merge
- New journal source types: `assets.revaluation`, `assets.impairment_reversal`; disposals and runs keep `assets.disposal` / `assets.depreciation_run`. FU5's prefix enforcement covers them.
- `assert_module_open(..., 'ASSETS')` call sites added: run preview and post, transfer, dispose, revalue, impair, impairment reversal.
- The `revaluation_reserve` role account is equity and posted only by PracAssets: flag it `is_control` (owner ASSETS) in FU5's account map.
- `check_migrations.py` failed only on the deliberate 156 -> 170 gap at the time (closed at the FU5 merge: FU6's migrations renumbered 164-177); 171-173 follow 170.

## Tests
- Unit (no DB): `tests/test_fu6_05_runs.py` (3), `tests/test_fu6_05_lifecycle.py` (5), `tests/test_fu6_05_import.py` (5).
- Technical (`pracfinance_fu6_test`): `test_fu6_05_run_preview.py` (4: preview then post + idempotent; closed period blocks post; preview / post mismatch refused; run scoped to its company), `test_fu6_05_lifecycle.py` (4: sale gain and write-off loss postings; partial disposal maths + next run + tax book; revaluation up / down / back; impairment reversal and the closed period for every action), `test_fu6_05_import.py` (1: template, preview with row errors, commit refused, tie-out, commit with no journal, tax openings, idempotent, depreciation from the as-of date).
- Regression: `test_fu6_03_assets.py` (9, step 0 and again after 5.2), `test_fu6_04_asset_lines.py`, `test_fu6_04_cwip.py`.
- Frontend: vitest `apps/assets` 28 (new `runs.test.ts` 3, `lifecycle.test.ts` 3, `importing.test.ts` 2); mocked Playwright `apps/assets/tests/screens.mock.cjs` mode `05` (26 checks).
- No linter in the repository (not added).

## Manual check
1. Depreciation: choose last month, Preview - check the lines, class totals and warnings; Post. Preview again: "already posted". Soft-lock a month, Preview it: refused with the PracAssets message.
2. Register > Dispose: A percentage 40, proceeds, account - the drawer shows cost out, depreciation out and the gain / loss; Confirm. The asset stays with 60% of its figures; History shows the partial disposal with its journal.
3. Register > Revalue: turn revaluation on, give an equity account the Revaluation reserve role (Payables > Settings), revalue up then down.
4. Opening import: Download template, fill two rows, upload, Preview - fix any row errors, check the tie-out, Commit. No journal appears in PracLedger; committing the same file again says "Already imported".

Screenshots: `docs/architecture/fu6-screens/05-depreciation-preview-1440.png`, `05-partial-disposal-1440.png`, `05-opening-import-1440.png`.
