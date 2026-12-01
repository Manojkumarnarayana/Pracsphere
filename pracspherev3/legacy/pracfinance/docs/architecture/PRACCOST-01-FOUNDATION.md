# PracCost phase 01 - shared dimensions and the cost-object foundation

Status: built 2026-10-22 on branch `praccost` (worktree `D:\pracspherev3-cost`), uncommitted. Prompt: `prompts/praccost/01-FOUNDATION-AND-DIMENSIONS.md`. Not accepted (spec/00): evidence below covers the throwaway database only.

## 1. What phase 01 delivers

| Area | Built |
|---|---|
| One identity per cost object | A cost object **is** a Ledger dimension value (`dimension_values`) of a registered kind. No second registry. |
| Registered kinds | `branch`, `cost_centre`, `project`, `product` (product / service), `customer` (`accounting/dimensions/service.DEFINITIONS`; costing meaning in `modules/cost/kinds.py`). A kind that is not registered cannot be made. |
| Costing metadata | `cost_object_profiles` (owner, unit of measure, description), one per value. |
| Links to existing masters | `cost_object_links`: explicit, company-scoped links to `cost_centres`, `cost_projects`, `inventory_items`, `customers` (one master row -> one object; one link per master type per object). Sales and sale lines are **not** cost objects; later phases reference billing records by id. |
| Legacy compatibility | `cost_centres` / `cost_projects` stay as projections. Creating, renaming or (de)activating a cost-centre or project object updates its legacy row in the same transaction; `POST /cost/cost-centres` and `/projects` also create the value + link; their GETs add `dimension_value_id`. PracAutoMate's `ensure_value(source_type='cost_centres')` finds the same value (TT-COST01-01). Old allocation runs keep legacy ids as targets. |
| Backfill | `modules/cost/backfill.py`, `POST /cost/foundation/backfill {dry_run}`; additive, repeatable, collision and orphan report, reconciliation. Section 4. |
| Hierarchy | `dimension_values.parent_id`, one tree per kind; cycle and depth (12) check under a lock on the definition row. |
| Validity | `valid_from` / `valid_to`, `active`; `dims.usable_on` is the single policy used by posting, the check API and (phase 03) assignments. |
| Historical names | `dimension_value_names` (code + name + `recorded_from`/`recorded_to`); `dims.name_as_of(value, timestamp)`. Codes never change. |
| Required dimensions | `dimension_requirement_rules` + `dimension_policy_settings`; shared evaluation `accounting/dimensions/policy.py`; enforced in `post_journal` (spec/04 V7 `dimension_required`). Section 5. |
| Cost elements | `cost_elements` with behaviour (`variable`, `fixed`, `semi_variable`, `step`, `not_set`), category, per-target default traceability; system buckets `UNCLASSIFIED` and `EXCLUDED` per company. |
| Versioned mappings | `cost_element_mapping_versions` + `cost_element_mappings` (account, optionally narrowed by one dimension value). One draft per company; published/superseded rows frozen by a DB trigger. `elements.classify` (pure). |
| API | `api/cost_foundation.py` (section 6), thin; rules in `modules/cost/*`. |
| UI | `apps/cost`: App.tsx split into `features/objects`, `features/elements`, `features/rules`, `features/allocations` (old screens moved, unchanged behaviour), `lib/decimal.ts`. |

## 2. Decisions (delegated small choices)

1. **Profiles, not a registry.** Hierarchy and validity live on `dimension_values` (spec/03 3.3 already names `parent_id`, `valid_from/valid_to`); owner/unit/description on `cost_object_profiles`.
2. **Codes are immutable** once saved (PAM matches cost centres by code and Tally exports them); names change with history.
3. **Name history by timestamp**, not by accounting date: a frozen report records when it was frozen, and `name_as_of(value, frozen_at)` returns the name it showed.
4. **Legacy kinds are linked only through the backfill or the legacy endpoints**, never by hand (avoids silently attaching the wrong legacy row). Product/customer links are chosen by a person.
5. **A create that repeats kind + code + name returns the existing object (200)**; same code with a different name, or a code that differs only in letter case, is a 409. That is the deterministic idempotency for masters.
6. **Required-dimension rules are rows, not `required_for_account_types[]`** on the definition (spec/03 3.3): a rule targets one account or an account type, has its own mode (`warn` / `enforce`) and an optional `effective_from`. Deviation recorded in spec/03.
7. **Two switches**: the company switch (`off` default / no row, `warn`, `enforce`) caps every rule; `warn` turns every rule into a warning for a safe rollout.
8. **Reversals are exempt** from the required-dimension rules and from value validity: a reversal mirrors a journal that was valid when posted (otherwise deactivating a cost centre would make old vouchers irreversible).
9. **Warnings are transient**: `post_journal` puts them on `journal.dimension_warnings` (not stored). Callers that want to show them read it; the check API shows the same findings before posting.
10. **Permissions**: objects, elements, mappings, backfill: `cost.view` / `cost.manage`. Rules and the rollout switch change what PracLedger accepts, so writes need `setup.manage`; reads and the read-only `POST /dimension-rules/check` need `cost.view` (`authorization_enforcement.permission_for_request`). No new permission codes.
11. **Direct/indirect is not a property of an element or account.** `cost_elements.traceability` only holds an optional default per target kind (`sale`, `product`, `customer`, `project`, `cost_centre`, `branch`); assignments decide.
12. **Mapping versions apply by date**: a date is classified by the published/superseded version with the latest `effective_from` on or before it. Publishing is refused when `effective_from` is in a soft-locked or hard-closed period, or earlier than the version in force.
13. **Migration number 179** (built as 200 on the branch, clear of FU5 157+, FU6 170+ and profitability 190; renumbered 179 at the merge into main, `PRACCOST-MERGE.md`).
14. **Default tab** of the Cost app is now Cost objects; tabs are deep-linkable (`#objects`, `#elements`, `#rules`, `#pools`, `#runs`, `#analysis`).

## 3. Data model (migration 179, additive, re-runnable)

See the header of `backend/migrations/179_cost_objects_foundation.sql`. Shared table touched: `dimension_values` (+`parent_id`, `valid_from`, `valid_to`, `revision`, `updated_at`, two CHECKs). `journal_lines` untouched. **The API must not run against a database without migration 179** (the ORM selects the new columns, `post_journal` reads `dimension_policy_settings`).

## 4. Backfill (per company, dry run first)

Rules (`backfill.plan`):
- legacy row already linked -> `already_linked` (name/active drift reported, never overwritten; the object is canonical);
- no value of that code -> `create` (value with the row's code/name/active, `source_type/source_id` = the row, profile, first name row, `backfill` link);
- value PracAutoMate made from this row -> `link` (old ids survive);
- otherwise a **collision**, reported and left alone: codes differing only in case (`case_duplicate_code`), value made from another row, value with no source, value linked to another row, invalid code;
- **orphans** reported: links whose master or object is gone, values whose `source_id` row does not exist.

Apply holds `pg_advisory_xact_lock(hashtext('cost-backfill:<entity>'))`; the plan, writes and one audit event (`cost.foundation.backfill`) commit together. Reconciliation per master: rows, linked rows, unlinked rows, objects of the kind (+ `*_after_apply` on a dry run). A second run reports only `already_linked`. Nothing runs automatically; no live data was migrated.

## 5. Required dimensions at the posting boundary

`post_journal` (all callers, including PAM, billing, payables, the manual journal API) after the existing account/set checks, unless `reversal_of_id` is set:
1. values in the lines' dimension sets must be usable on `effective_date` (`usable_on`), else `DimensionRequiredError` (an `AccountingError`, so existing `except AccountingError` handlers keep working; manual journal API answers 409);
2. `policy.check_lines`: with the company switch off or missing it is one indexed read and nothing else; `enforce` findings raise `DimensionRequiredError(findings)`; `warn` findings go to `journal.dimension_warnings`.

## 6. API (`/api/v1/cost`, company from `legal_entity_id` or `X-Legal-Entity-Id`)

| Method | Path | Permission |
|---|---|---|
| GET | `/object-kinds`, `/objects?kind&q&include_inactive`, `/objects/{id}`, `/object-masters?master_type&q`, `/object-owners` | `cost.view` |
| POST | `/objects` (201 created, 200 replay) | `cost.manage` |
| PATCH | `/objects/{id}` (`revision` required; only sent fields change) | `cost.manage` |
| POST | `/objects/{id}/deactivate`, `/reactivate`, `/links` (`revision`) | `cost.manage` |
| POST | `/foundation/backfill` `{dry_run}` | `cost.manage` |
| GET | `/elements`, `/element-mappings/versions`, `/element-mappings/versions/{id}`, `/element-mappings/coverage?version_id` | `cost.view` |
| POST/PATCH | `/elements`, `/elements/{id}`, `/elements/{id}/deactivate|reactivate` | `cost.manage` |
| POST/PUT | `/element-mappings/versions` (open draft), `/versions/{id}` (save draft rows), `/versions/{id}/publish`, `/versions/{id}/discard` | `cost.manage` |
| GET | `/dimension-rules`, `/dimension-rules/settings` | `cost.view` |
| POST | `/dimension-rules/check` (read-only) | `cost.view` |
| POST/PATCH/PUT | `/dimension-rules`, `/dimension-rules/{id}`, `/dimension-rules/{id}/deactivate`, `/dimension-rules/settings` | `setup.manage` |

Errors use the platform envelope with stable codes: `not_found`, `conflict`, `revision_conflict`, `validation_failed`, `hierarchy_cycle`, `period_locked`, `permission_denied`. A record of another company answers 404.

## 7. Evidence

Throwaway database `pracfinance_cost_test` (127.0.0.1:5440) only, 2026-10-22/23:

- `tests/test_cost_foundation.py` UT-COST01-01..07 + `tests/test_cost.py`: 11 passed (pure).
- `tests/pam/technical/test_praccost01_foundation.py` TT-COST01-01..09: 9 passed (TT-01 in one run, TT-02..09 in a second run; a third combined run was lost when the dev Postgres/Docker engine stopped answering).
- Legacy suite `pytest tests --ignore=tests/pam`: before 501 passed / 56 failed; after 508 passed / 56 failed, the identical 56 (53 known Pulse auth + 3 `test_pulse.py`); +7 are the new UT-COST01 tests.
- PAM technical regression (posting boundary changed): `test_pam048_dimensions`, `test_fix_reversed_journal_balances`, `test_pam016_posting`, `test_pam004_foundation`: 72 passed.
- PAM unit tier `tests/pam/unit`: 2535 passed, 1 skipped.
- `check_route_permissions`: passed. `check_migrations.py`: at the time only the expected gap 157..199 (the branch numbered this migration 200); contiguous after the merge renumbering (`PRACCOST-MERGE.md`).
- `pnpm --filter @pracfinance/cost build`: passed.
- UI: Playwright against the built app (`vite preview` :5500) with an in-browser mocked API that follows these contracts (the dev Postgres was unreachable at the time, so no end-to-end UI run against the real API): objects tree, backfill preview/apply with collisions, edit/rename with name history, parent list excluding descendants, invalid validity blocks save, create project with unit, inactive object, elements + draft mapping save, published version view, rules rollout switch and line check (warn and enforce), allocation pools still render, 390px phone width with no horizontal scroll; no console errors.

### 7.1 End-to-end UI against the real API (2026-10-23, carried into phase 02)

Worktree API on 127.0.0.1:8055 against `pracfinance_cost_test` (header auth), built app on `vite preview` :5500 proxying to it. Demo company seeded through the real endpoints (masters by SQL; cost objects, elements, mapping v1 + draft v2, rollout `warn` and two rules through the API). Playwright drove: objects list (tree, owner, validity, inactive CANTEEN), backfill preview with the `Fac`/`FAC` case collision and "nothing left to bring in" on a second run, Warehouse editor (invalid validity disables Save), create project P-300 (a repeat is the 200 replay), rename HYD with name history, customer filter, elements and coverage (8 accounts = 4 mapped + 3 unclassified + 1 excluded), draft save, rules page (2 rules; "Would post, with a warning" under `warn`; after switching to Enforce "Would be blocked - needs a cost centre (blocks)"; with WH chosen only the branch warning remains), allocation pools, 390 px with no horizontal scroll; no console errors. Screenshots were looked at (session scratchpad `shots_real/`, not in the repo).

Bugs found and fixed:
1. Required dimensions: while loading, the Rollout panel said "Not configured - off" and the rules table "No rules yet" (a false state; on this database the requests take about 1.2 s). It now says "Loading..." until the settings arrive (`features/rules/DimensionRulesPage.tsx`).
2. Required dimensions: a verdict from "Try a line" stayed on screen after the rollout level changed, so it described the previous level. Changing the level now clears it.
3. Backfill reconciliation table: numeric headers were left-aligned over right-aligned numbers (`features/objects/BackfillPanel.tsx`).
4. Cost objects: after a save the "Loading cost objects..." row was drawn above the still-visible rows; it now shows only when there is nothing to display yet (`features/objects/CostObjectsPage.tsx`).

The 9 TT-COST01 tests were re-run in one combined run: 9 passed (170 s), and again together with the 11 TT-COST02 tests: 20 passed (204 s).

## 8. Not done in phase 01 (for later phases)

- No UI to add attribute-narrowed mapping rows (API supports them; the UI keeps existing narrowed rows on save).
- No "impact preview" of a rule over past postings before enforcing.
- Warnings in `warn` mode are not persisted or shown by the posting modules' own screens.
- The older posting callers (Billing, Payables, Cash, Assets, Expenses, Inventory, Close) still post no dimensions (GAP-PAM-59); enforcing a rule on an account they post to will block them - the rollout switch defaults to off for this reason.
- Trial-balance dimension filter and a Ledger screen for dimensions remain open (GAP-ACC-04).
- Allocation runs still target legacy ids; reusable versioned drivers (GAP-CST-01) and profitability (GAP-CST-02) are later phases.
