# FU6 summary - Payables line classification and the PracAssets upgrade (Parts 01-07)

Feature Upgrade 6 (prompts/featureupgrade6), built 2026-10-22 / 2026-10-23 on branch `fu6-assets-payables` in the worktree `D:\pracspherev3-fu6`. Not pushed or deployed; no migration was run on the dev (5440) or Docker (6401) database. **FU5 (`fu5-ledger`) was merged into this branch on 2026-10-25** (see "FU5 merge" below and `FU6-MERGE-FU5.md`); Part 08 is still **gated** (below). Per-part narratives: `FU6-01-*.md` .. `FU6-07-*.md`.

## What was built
| Part | What | Doc |
| --- | --- | --- |
| 01 | Account roles (8 roles per company) and the one control-account map; bill lines with their own type, debit account and cost centre (header account optional); per-line posting with one guard (`validate_line_account`); PAYABLES module-period hook (`assert_module_open`); payables screen split into components; shared entity-default fix in `packages/ui` | FU6-01-BILL-LINES-AND-ACCOUNT-ROLES.md |
| 02 | Per-line ITC category (eligible / 17(5) with clause / capital goods), reverse charge and TDS (bill or line mode, PracAutoMate's rule set); balance due = total - TDS; tax options endpoint; bill form tax panel | FU6-02-LINE-TAX-ITC-RCM-TDS.md |
| 03 | Asset classes with WDV, residual %, Schedule II life, income-tax block; 10 statutory templates; put-to-use date, tags, pending capitalisation, typed source link, counter-account filter; SLM-by-days / WDV book engine and a memo income-tax book | FU6-03-ASSET-CLASSES-BOOKS-SOURCE.md |
| 04 | Inventory, fixed asset, capital WIP and prepaid bill lines creating a stock receipt / assets / CWIP cost / prepaid schedule on the bill's ONE journal; CWIP projects and capitalisation; monthly prepaid amortisation; smart line-type suggestion | FU6-04-BILL-TO-STOCK-ASSETS-CWIP-PREPAID.md |
| 05 | Depreciation run preview -> post; disposal kinds (sale / scrap / write-off), partial disposal, revaluation, impairment reversal; Excel opening import with GL tie-out and no journal | FU6-05-ASSET-LIFECYCLE-DEPRECIATION-IMPORT.md |
| 06 | Schedule III fixed asset register (tangible / intangible, CWIP ageing), book and Form 3CD depreciation schedules, additions and disposals (all with .xlsx); CARO physical verification; asset tags and QR labels (`qrcode@1.5.4`) | FU6-06-ASSET-REPORTS.md |
| 07 | Fixed assets GL vs register (card + PracClose warning `assets_gl_vs_register`); unregistered asset balances tool (link nivah.import-style lines to new register assets or a CWIP project, no posting); payables GL vs open bills, historical bills and historical payments from GL lines (no new journal); wider `ap_to_gl` | FU6-07-RECONCILIATION-AND-CLEANUP.md |

## Commits (branch `fu6-assets-payables`, oldest first)
| Part | Commits |
| --- | --- |
| prompts | `ed863eeb9` split, `0ecd76c8c` align with FU5 (on main before the branch) |
| 01 | `4a6d6a874` 1.0, `910be3b39` 1.1, `18cdc83b5` 1.2, `78c661aa1` 1.3, `f49e99f2c` 1.4 |
| 02 | `0a59cbdec` 2.1, `b12481056` 2.2, `1f9bc3a62` 2.3 |
| 03 | `f2bc3fde5` 3.1, `9a3274a40` 3.2, `67cc479b3` 3.3, `a4285a936` 3.4 |
| 04 | `16a10aca5` 4.1, `04d74ca23` 4.2, `90d8df30a` 4.3, `1669f6db4` 4.4, `9efc7ee05` 4.5, `0b98e3510` 4.6 |
| 05 | `6ffe9cbd1` 5.1, `a4578d186` 5.2, `c4c75142a` 5.3 |
| 06 | `29513aeb7` step 0 (harness mode 03 fix), `4c7636927` 6.1, `2bf6d4fe0` 6.2, `4648a357a` 6.3, `031068b7b` 6.4 |
| 07 | `c602c36ce` 7.1, `8fce3f8fb` 7.2, `7c55877ee` 7.3, this summary (FU6 wrap-up) |

**Correction (not rewritten in history):** the step-0 commit `29513aeb7` says "16 / 16 checks pass"; harness mode 03 has **15** checks (15 / 15), as the FU6-06 doc records and every later run shows.

## Migrations 164-177 (170-183 on the branch; renumbered after FU5's 157-163 at the merge, same order) + 178 (merge backfill)
| No. | File | What |
| --- | --- | --- |
| 164 | `164_fu6_account_roles.sql` | `account_roles`; backfill trade payables / stock roles |
| 165 | `165_fu6_bill_lines.sql` | bill line type, account, cost centre, Part 04 fields; header debit account nullable |
| 166 | `166_fu6_bill_line_tax.sql` | line ITC category, RCM, TDS; bill TDS mode / totals, RCM total |
| 167 | `167_fu6_asset_classes_books.sql` | class policy columns, asset put-to-use / tag / source / pending; `tax_block_openings`, `asset_settings` |
| 168 | `168_fu6_asset_event_journal.sql` | `asset_events.journal_id` |
| 169 | `169_fu6_cwip_projects.sql` | `cwip_projects`, `cwip_project_costs` |
| 170 | `170_fu6_prepaid_schedules.sql` | prepaid schedules, runs, entries |
| 171 | `171_fu6_depreciation_run_preview.sql` | run status / preview |
| 172 | `172_fu6_asset_lifecycle.sql` | signed event changes, disposal kind, revaluation figures |
| 173 | `173_fu6_asset_opening_import.sql` | `asset_import_batches` |
| 174 | `174_fu6_asset_class_nature.sql` | `asset_classes.asset_nature` |
| 175 | `175_fu6_asset_verifications.sql` | `asset_verifications`, verification cycle |
| 176 | `176_fu6_asset_gl_links.sql` | `asset_gl_links` (unique journal line) |
| 177 | `177_fu6_historical_bills.sql` | `supplier_bills.is_historical` / `historical_journal_line_id`, `payables_historical_lines` |
| 178 | `178_fu6_role_control_flags.sql` | merge backfill: existing `trade_payables` / `stock` / `cwip` / `revaluation_reserve` role accounts flagged `is_control` (never prepaid) |

`check_migrations.py` failed only on the deliberate 156 -> 170 gap on the branch; since the FU5 merge the files are 164-177 and it passes.

## Endpoint groups (all with permission mappings; `check_route_permissions` passes)
- **Setup** (01): `GET/PUT /setup/account-roles`, `GET /setup/account-roles/suggestions` (`setup.view` / `setup.manage`).
- **Payables**: bills accept typed lines (01, 04) and line tax (02); `GET /payables/tax-options` (02); `GET /payables/bills/{id}/line-links`, `POST /payables/bills/suggest-lines`, `GET /payables/prepaid-schedules`, `GET /payables/prepaid-amortisation-runs[/preview]`, `POST /payables/prepaid-amortisation-runs` (04); `GET /payables/reconciliation`, `POST /payables/historical-bills`, `POST /payables/historical-payments` (07).
- **Assets - classes and books** (03): `GET /assets/class-templates`, `POST /assets/classes/from-template`, `PATCH /assets/classes/{id}`, `GET /assets/tax-book`, `GET/PUT /assets/settings`, `GET/PUT /assets/tax-block-openings`, `GET /assets/counter-accounts`, `GET /assets/source-options`, `GET /assets/{id}/source`, `POST /assets/{id}/capitalise`.
- **Assets - CWIP** (04): `GET/POST /assets/cwip-projects`, `GET /assets/cwip-projects/{id}/costs`, `GET /assets/cwip-journal-lines`, `POST /assets/cwip-projects/{id}/link-journal-line`, `POST /assets/cwip-projects/{id}/capitalise`.
- **Assets - runs, lifecycle, import** (05): `POST /assets/depreciation-runs/preview`, `GET /assets/depreciation-runs/{id}`, `POST /assets/depreciation-runs/{id}/post` (old `POST /depreciation-runs` = preview + post); `POST /assets/{id}/revalue`, `POST /assets/{id}/impairment-reversal` (dispose gains kinds / partial); `GET /assets/import/template`, `POST /assets/import/preview`, `POST /assets/import/commit`, `GET /assets/import/batches`.
- **Assets - reports** (06): `GET /assets/reports/{register,depreciation-schedule,tax-schedule,additions,disposals}` (`?format=xlsx`), `GET /assets/reports/verification`, `POST/GET /assets/{id}/verifications`.
- **Assets - reconciliation** (07): `GET /assets/reconciliation`, `GET /assets/unregistered`, `POST /assets/unregistered/link`.

## Decisions that change existing behaviour
- **Bills (01)**: `expense_account_id` is optional; bills post one debit per line; line accounts may not be income / equity / another module's control account (header-only payloads keep the old rule); line errors answer 422; a soft-locked or closed PracPayables period refuses bill create / post / debit-note post (409 `module_period_closed`); debit notes reverse per line account.
- **Bills (02)**: `balance_due = total - TDS`; header tax totals exclude self-assessed RCM GST; input credit is split per line component; the PracBank suspense unwind subtracts TDS when it recomputes a bill's balance.
- **Assets (03)**: depreciation is charged by days from the put-to-use date (pre-FU6 assets' monthly charge changes from a flat month to days), missed months are caught up in the next run instead of being refused; `POST /assets` refuses counter accounts other than bank / cash and the trade payables / CWIP / supplier advance roles (422); Capitalise needs `assets.post`; a new asset's residual defaults to the class %.
- **Bills (04)**: bill posting and its side effects are one transaction; debit notes against bills with inventory or prepaid lines are refused (409); a debit note on asset / CWIP lines reverses line by line; `POST /assets` refuses a bill line that already made its asset.
- **Assets (05)**: `POST /depreciation-runs` = preview + post (re-computed, 409 if it differs); lifecycle actions dated before posted depreciation are refused; a full disposal charges depreciation to its date in the disposal journal; pending / draft assets cannot be impaired.
- **Close (07)**: `ap_to_gl` reads every trade payables role account (a company with AP loaded by a GL loader now sees that difference and is blocked until it imports historical bills); a new non-blocking check `assets_gl_vs_register` (check count 13 -> 14; first use of `warning` by an automated control).
- **Payables (07)**: debit notes against historical bills are refused; `PaymentAllocationRead.settlement_account_id` is nullable (historical payments).
- **Assets (07)**: an asset's `journal` source may name a journal line; assets registered from GL lines with opening figures are balances brought forward (register opening columns, not tax additions).

## GAP items opened (spec/11)
- Payables: GAP-PAY-04..07 (01), GAP-PAY-08..11 (02), GAP-PAY-12..13 (04), GAP-PAY-14 (07).
- Assets: GAP-AST-03..05 (03), GAP-AST-06..07 (04), GAP-AST-08..11 (05), GAP-AST-12..14 (06), GAP-AST-15..16 (07).
- Inventory: GAP-INV-04..05 (04).
- Narrowed: GAP-PAY-03 (01), GAP-AST-01 / 02 (03, 04, 05), GAP-AST-03 (06), GAP-CLS-01 (07).

## FU5-merge checklist (from every part's notes) - all done 2026-10-25, see "FU5 merge"
1. `accounting/module_periods.assert_module_open`: its body delegates to FU5's `period_module_status` check; keep FU6's keyword-compatible signature (FU5 orders `(session, entity, module, doc_date, *, for_adjustment)`) or adapt the call sites: bill create / post / debit-note post (PAYABLES, + INVENTORY / ASSETS when lines need them), asset create, capitalise, depreciation run preview and post, transfer, dispose, revalue, impair, impairment reversal, CWIP capitalise (ASSETS), prepaid run (PAYABLES).
2. FU5's global 409 mapping and FU6's `module_period_closed` handler in `core/errors.py` become one.
3. `accounts.is_control` / `control_module`: flag the `trade_payables`, `stock`, `cwip` role accounts, the class asset and accumulated depreciation accounts (ASSETS) and the `revaluation_reserve` role account (ASSETS); optionally `tds_payable` / `gst_rcm_payable`; keep `prepaid` role accounts OUT (bill lines debit them). `control_accounts` then also reads `is_control`.
4. Journal source types keep module prefixes for FU5's `post_journal` enforcement: `payables.bill`, `payables.prepaid_amortisation`, `assets.capitalisation`, `assets.depreciation_run`, `assets.cwip_capitalisation`, `assets.disposal`, `assets.revaluation`, `assets.impairment_reversal`. Opening imports, unregistered-balance links and historical bills / payments post nothing.
5. `assets_gl_vs_register`: ONE check under that key, fed by `modules/assets/reconciliation.py` (`reconcile` + `close_evidence`, built on `reports.load_book` / `position`); non-blocking until GAP-AST-15. FU6's `NON_BLOCKING_CHECKS` and FU5's checklist changes become one mechanism.
6. `ap_to_gl`: keep the widened GL side (`payables.reconciliation.ap_gl_accounts`).
7. FU5's reversal / unwind code must not reverse allocations with `source_type='payables.historical-payment'` (their journal is the loader's journal).
8. Renumber migrations 170-183 after FU5's 157+ (the files are re-runnable; identifiers <= 63 chars). Done: 164-177.
9. Do not edit `automate/vouchers/control.py` (FU5 seeds from it; FU6 only calls it).

## Part 08 - gated
Part 08 (shared shell and `PeriodRangePicker` on PracPayables and PracAssets) needs FU4 Part 01 (the picker in `packages/ui`) and FU5 Phase 1 (the Finance Home shell extracted into `packages/ui`) merged on the branch. FU5 Phase 1 is not on `fu6-assets-payables`, so Part 08 was not started (copying finance-home components would make a third shell).

## Tests and gates at the end of Part 07
- Legacy backend suite (`pytest tests --ignore=tests/pam`): 581 passed, 28 skipped, 56 failed - exactly the known 53 Pulse failures in `test_authorization_enforcement.py` and 3 in `test_pulse.py`.
- FU6-07 technical tests 7 / 7; close and FU6 payables / assets regression (50 + 17 tests) passed; vitest assets 42, payables 26; both apps build.
- PAM regression `test_pam052_bridges`, `test_pam016_posting`, `test_pam048_settlement`: 67 passed after Part 07.
- No linter in the repository (not added).

## FU5 merge (2026-10-25)
`fu5-ledger` merged into this branch; full record and decisions D1-D10 in `FU6-MERGE-FU5.md`. Commits: `7932c7236` merge (16 conflicts), `efd214963` migrations 170-183 -> 164-177, `e579c8e6d` checklist items 3, 4, 7, this summary update.
- Checklist 1-2: FU5's `module_periods.py` is the one implementation; every FU6 call site uses its signature `(session, entity, module, doc_date)`; one 409 handler. `PayablesPeriodClosedError` is both a `ModuleClosedError` and a `PayablesError`. FU6's interim GL-status read is gone (a soft-locked GL alone no longer stops a document; the engine decides the posting).
- Checklist 3: role accounts (`trade_payables`, `stock`, `cwip`, `revaluation_reserve`) and asset-class accounts flagged `is_control` (roles write path, class writes, FU5's first seed, migration 178 for existing role rows); `prepaid` never; `control_accounts()` reads `is_control`.
- Checklist 4: the FU6 source types are in `KNOWN_JOURNAL_SOURCE_TYPES`; FU5's scan test passes.
- Checklist 5: one `assets_gl_vs_register` (`close/ties.assets_tie` on `assets/reconciliation.py`), **warning, not blocking** (D3); FU5's label kept; check count 19.
- Checklist 6: `ap_to_gl`'s widened GL side kept. Checklist 7: PracLedger reverse refuses a journal carrying historical bills / payments or asset GL links. Checklist 8: done (164-177). Checklist 9: `vouchers/control.py` untouched.
- FU5-07 banners now in FU6's components (payables: bill form, debit notes, payments, prepaid run; assets: capitalise, depreciation run, lifecycle drawer, CWIP capitalise); harness mode `m5` in both apps.
- GAP numbers: no collision, nothing renumbered (D9). Test DB: `PRACFINANCE_TEST_DB_NAME`, `PAM_TEST_DB_NAME` still accepted.
- Part 08 is now unblocked (FU5's `AppShell` and FU4's picker are both on the branch) but was not started in the merge.
- Tests after the merge: see `FU6-MERGE-FU5.md` "Tests and gates" (legacy = the known 56 failures only; FU5 technical 100, FU6 technical 73, PAM regression 67, all passed; 20 builds; vitest and every mocked harness passed).
