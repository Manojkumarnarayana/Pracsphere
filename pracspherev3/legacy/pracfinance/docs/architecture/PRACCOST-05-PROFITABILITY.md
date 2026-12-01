# PracCost phase 05 - profitability, unit economics and cost sheets

Status: built 2026-10-23 on branch `praccost` (worktree `D:\pracspherev3-cost`), uncommitted. Prompt: `prompts/praccost/05-PROFITABILITY-AND-COST-SHEETS.md`. Not accepted (spec/00): the evidence below covers the throwaway database only. Phase 06 (allocation engine and costing close) has not started, so **every figure is before allocation**.

## 1. What phase 05 delivers

| Area | Built |
|---|---|
| Report service | `modules/cost/profitability.py` (+ pure `profit_logic.py`): one phase 03 attribution resolve (`attribution.resolve_full`, which also returns the classified source rows) gives cost **entries** (each published portion, reversal mirror, posted-dimension portion, rule/default portion, and each line's unassigned part) and **revenue entries** (counted revenue lines). Nothing sums historical allocation runs; the legacy `GET /cost/profitability` (allocated cost only) stays for the *Allocated cost* screen. |
| Groupings | sale, sale line, customer, project, product/service, cost centre, branch. A portion has at most one value per kind, one sale and one sale line, so it lands in exactly one row of any grouping: joined dimensions never multiply rows. Sale and sale-line views are never added together. |
| Margins | direct margin = revenue - direct cost; **margin before allocation** = revenue - direct - indirect cost assigned to the object; contribution = revenue - variable cost, only when every cost of the row has behaviour variable or fixed (else `null` + amount undefined); fully loaded margin and allocated overhead are `null` with the reason (phase 06). Margin % is `null` with `no_revenue` / `negative_revenue`. |
| Intersecting filters | `object_id` (repeatable, at most one per kind; a parent includes its sub-tree) and `sale_id`; a filtered view states that unassigned cost (no object) is outside its scope. |
| Hierarchy | rows for hierarchical kinds carry `rollup` (own + descendants) and ancestors without own activity are added as zero rows; reconciliation uses own figures only. |
| Recognition and periods | cost by line date (journal effective date; a reversal on its own date); revenue by revenue-line date: invoice on posting, credit note (sales return) on its own date against its invoice, void on the void date. Sale views add **other periods** columns (cost/revenue of the same sale dated outside the period, in a two-year window centred on the period) and a whole-life margin, never mixed into period figures; sales with activity only outside the period are listed apart. A row whose invoice is outside the period is flagged. |
| Sale-line revenue | invoice/credit-note document lines (taxable amounts with the event's sign and quantity), dated by their journals; the difference to ledger revenue (charges, round-off, credit notes by amount) is an explicit residual, so revenue still reconciles to the ledger. Unit economics per sale line: revenue and cost per unit of the period's net quantity. |
| Customers via sale | a portion or revenue line naming a sale reaches the customer cost object linked to the sale's billing customer (`cost_object_links`, explicit only), marked `via_sale`. |
| Reconciliation | per report: costs counted = rows + shared pools (awaiting allocation) + attributed-but-not-this-grouping (by reason, e.g. whole invoice) + unassigned (by reason), difference 0; revenue counted = rows + not attributed (by reason); **by account** and by source and route; pools listed; allocation transfers `available: false` (phase 06 offsets plug in here); not-counted lines (duplicates, outside book of record, no FX rate, excluded) from phase 02. |
| Object detail | `GET /profitability/objects/{kind}/{id}?basis=period|lifetime`: figures, waterfall, monthly trend, cost by element (direct/indirect, behaviour), contributing lines with mapping lineage (assignment version, rule code/version, posted dimensions, via sale), source drill-down, revenue lines, bridge from posted actuals (cost posted with the object's dimension - moved out + added by assignments/rules = view), roll-up, sale lines + whole-invoice cost for a sale. |
| Export | `GET /profitability/report.csv` - same filters; header with company, period, currency, grouping, filters, before-allocation, source basis, freshness, rule/policy/mapping versions, assignment versions used, generated-at; rows and reconciliation (incl. by account) with exact decimal amounts; text cells guarded against CSV injection (`= + - @ tab CR` get a leading quote; numbers stay numbers). |
| Cost sheets | migration 182: `cost_sheets` + `cost_sheet_versions` (draft -> published -> superseded / discarded; one draft and one live per sheet; frozen by trigger; manual quantity CHECK). `modules/cost/cost_sheets.py`: basis period or lifetime, quantity `manual` (with unit + evidence), `invoice_lines` (sale / sale line only: invoiced less credited quantity; mixed units -> no unit cost) or `none`; units differing from the cost object's unit need an approved `cost_unit_conversions` row; sections direct materials / direct labour / other direct / overhead (defaults by classification and element words, overridable per element); unit cost per section and total (4 extra decimals) or the reason it is unavailable; never a production quantity derived from sales. Scenario: hypothetical adjustments, quantity and revenue change computed beside the actual, nothing written. |
| UI | Nav group **Profitability** (Profitability, Cost sheets), switched on; Overview footnote opens it. `features/profitability/`: `ProfitabilityPage` (period, grouping, intersecting filters, KPIs incl. "Fully loaded: not available yet", table with margin bars, tree roll-ups, other periods, unit economics, reconciliation incl. by account, not-in-figures, CSV export), `ProfitDetailDialog`, `CostSheetsPage` (definitions, versioning, computed sheet, what-if), hand-built SVG/CSS `charts.tsx`, `styles/profitability.css`. |
| Mapper hand-off | `SplitEditor.ProfitPreview` now reads `/profitability/objects/{sale|sale_line}/{id}?basis=lifetime` and overlays only the delta (`existing = report cost - this line's current saved portions on the target; margin = revenue - existing - new portions`), so the preview equals the report after saving (demo 80,000 - 45,000 - 7,200 = 27,800). |

## 2. Decisions (delegated small choices)

1. **No allocated overhead from legacy runs.** Runs have status draft/completed only, no publication state, may overlap pools and direct assignments (rent in a pool and also assigned), and target legacy ids; a single published version cannot be selected safely. Fully loaded margin is shown as unavailable; `meta.allocation.legacy_runs_existing` is reported with `legacy_runs_used: 0`.
2. **Pooled portions** (a portion naming a pool, with or without objects) are shared cost awaiting allocation: pools bucket, shown as `pooled` on a row they also name, never in its cost.
3. **Indirect classified portions** count in margin before allocation (traced overhead), not in direct margin.
4. **Contribution** requires every cost of the row to be variable or fixed; semi-variable/step/not set/unclassified make it unavailable (no splitting heuristics).
5. **Customer via sale** uses only the explicit billing-customer link; demo seed now links C-ABC/C-SUN and gives products unit kg.
6. **Recognition** as in section 1; sales returns reduce revenue on the credit-note date; other-period figures are separate columns, not lifetime totals in the period.
7. **Lifetime** = two-year window (phase 02 read ceiling): centred on the invoice date for sales/sale lines, ending on the end date for cost objects. Sale-view "other periods" use a two-year window centred on the period; if that window exceeds the 50,000-line ceiling the columns are omitted with a note.
8. **Currency**: entries are functional currency only (phase 02); a requested other currency is 422 `currency_incompatible`; the pure aggregator refuses mixed currencies.
9. **Amounts on the wire** use `exact()`: two decimals when lossless, else every digit.
10. **Routes stay under `/api/v1/cost`** (`/profitability/report|report.csv|objects/...`, `/cost-sheets...`, `/cost-sheet-versions/...`). `POST /cost-sheets/compute` is read-only -> `cost.view`; definition writes `cost.manage`. No new permission codes.
11. **Cost-sheet definitions are management metadata**, not period-locked; figures are always live actuals; versions append-only, optimistic revision, audit `cost.cost_sheet.create|draft|save|publish|discard`. Same code + name + target = 200 replay, otherwise 409.
12. **Rule versions**: report meta lists the rule versions that attributed lines in the period (codes + version numbers), with ledger/Tally freshness and the last assignment/rule publication time, because rule attribution is live (phase 03 decision).
13. **Migration 182** follows 179-181 (built as 203 on the branch; renumbered at the merge after FU5 157-163 and FU6 164-178, `PRACCOST-MERGE.md`; profitability-lots 190 is not merged).

## 3. Relation to the lot-wise inventory profitability (unmerged, `D:\pracspherev3-profit`)

That session built `/api/v1/profitability` (module `modules/profitability`, migration 190, permissions `profitability.view|manage`, UI in `apps/inventory`): FIFO matching of sale lines to purchase lots, landed cost per kg and a P&L bridge to Pulse. PracCost phase 05 does not touch it and avoids collisions: cost-prefix routes, `modules/cost/profitability.py` / `profit_logic.py`, migration 182, existing `cost.*` permissions. They answer different questions (lot/kg margin from inventory documents vs. management attribution of ledger costs to sales/objects) and can disagree by design; at merge, decide whether lot landed cost should feed PracCost as an assignment source (phase 07) - no data is shared today. Only the idea of hand-built SVG charts was reused.

## 4. API (`/api/v1/cost`, company from `legal_entity_id` or `X-Legal-Entity-Id`)

| Method | Path | Permission |
|---|---|---|
| GET | `/profitability/report?from_date&to_date&group_by&object_id*&sale_id&currency` | `cost.view` |
| GET | `/profitability/report.csv` (same parameters) | `cost.view` |
| GET | `/profitability/objects/{kind}/{id}?from_date&to_date&basis=period|lifetime&currency` | `cost.view` |
| GET / POST | `/cost-sheets` (create: `{code, name, target_kind, target_id, content}`; 201 / 200 replay) | `cost.view` / `cost.manage` |
| GET | `/cost-sheets/{id}` | `cost.view` |
| POST | `/cost-sheets/{id}/versions` (open draft from live; 201 / 200 when open) | `cost.manage` |
| PUT | `/cost-sheet-versions/{id}` `{revision, content}` | `cost.manage` |
| POST | `/cost-sheet-versions/{id}/publish|discard` `{revision}` | `cost.manage` |
| POST | `/cost-sheets/compute` `{from_date, to_date, sheet_id?, version_id?, target_kind?, target_id?, content?, scenario?}` (read-only) | `cost.view` |

Errors: `validation_failed`, `not_found` (another company's object, sale or sheet), `conflict`, `revision_conflict`, `currency_incompatible` (422).

## 5. Evidence (throwaway database `pracfinance_cost_test`, 127.0.0.1:5440, 2026-10-23)

Python: main venv, `PYTHONPATH` = this worktree's backend (imports resolve to `D:\pracspherev3-cost\pracfinance\backend\app`).

- Migration 182 applied twice (second a no-op); the PAM fixture recreate applies 179-182.
- Pure `tests/test_cost_profitability.py` UT-COST05-01..15 (demo 27,800; joined dims once per grouping; buckets and by-account reconcile; credits/reversals across periods; zero/negative/empty; currency refusal; contribution availability; direct/indirect; intersecting filters + hierarchy roll-ups; sale-line whole-invoice and residual revenue; bridge; unit cost and cost sheet incl. hypothetical; other periods + trend; CSV injection and exact amounts; 10 route permissions): **24 passed**. All cost pure tests: **86 passed**.
- DB `tests/pam/technical/test_praccost05_profitability.py` TT-COST05-01..09: 01 preview == saved report 27,800 (sale grouping, detail period + lifetime, delta overlay), meta versions/freshness; 02 totals = phase 02 source totals and per-account counted cost, replacement not added (history superseded/published); 03 joined dims once in project/sale/sale_line/customer, customer via sale link, unit economics, intersecting filters; 04 supplier credit, source reversal Sep/Oct netting, sales return by line and credit by amount (residual), negative-revenue margin; 05 empty period, zero revenue, rule version in meta, pool bucket, bridge, lineage; 06 USD 422, bad grouping/filters 422/404, tenancy 404/empty, viewer reads; 07 CSV contents and exactness; 08 cost sheets: invoice-lines refused for a product, JSON number refused, viewer 403, replay 200, no live 409, bag vs kg without/with approved conversion, frozen trigger, scenario writes nothing, stale revision 409, versions superseded/published, audit, other org 404; 09 sale-line sheet from invoice lines, mixed units -> no unit cost. With TT-COST01..04: **45 passed** (311 s).
- Legacy `pytest tests --ignore=tests/pam`: **583 passed / 56 failed** = baseline 559/56 + 24 UT-COST05; the 56 are the known 53 `test_authorization_enforcement` + 3 `test_pulse.py`.
- `check_route_permissions`: passed. `check_migrations.py`: at the time only the known gap 157..199 (the branch numbered PracCost 200+); contiguous after the merge renumbering.
- `pnpm --filter @pracfinance/cost build`: passed (bundle 519 kB, above Vite's 500 kB advisory).
- Browser, real API (uvicorn 8055, header auth) + built app (`vite preview` 5500), fresh seed per run:
  - `apps/cost/tests/praccost05-profitability.e2e.cjs`: **64 passed, 0 failed** (P report before freight 80,000-45,000=35,000, KPIs, banner, void sale, reconciliation by account, axe 0, no writes; Q Mapper preview 27,800 -> publish -> report row 27,800 / 34.75 %, detail lineage, sale lines, charts, source drill-down, whole-life basis, axe 0; R customers via sale link 1,05,000, sale lines whole-invoice bucket and per-bag, filters; S CSV download contents; T sale cost sheet 52,200 / 200 bags = 261.00, what-if 47,200 hypothetical with only compute requests, product sheet bag vs kg reason, axe 0; U 390 px no horizontal scroll on report, detail and cost sheets, axe 0, Overview link; V company DMT isolation, viewer read-only).
  - Phase 04 `praccost04-mapper.e2e.cjs`: **90 passed, 0 failed** after two harness adjustments (Profitability is now available rather than "not yet available"; the profit panel loads the report asynchronously, so the reads wait for `.mp-profit-figs`).
  - Screenshots looked at: session scratchpad `p05/final2/` (P01, Q01-Q05, R01-R03, T01-T03, U01-U03, V01), `p05/u390/U02-detail-390.png`, `p04reg2/`.
- Bugs found by the browser runs and fixed: visually hidden captions escaping unpositioned scroll wrappers widened the page at 390 px; row headers inherited the uppercase column-header style; quantities showed six decimals; a single-month trend chart scaled to the dialog width; the detail dialog's grid tracks overflowed at 390 px; cost-sheet audit payload with Decimals failed to serialise.

## 6. Not done / limits

- Allocated overhead and fully loaded margin wait for phase 06 (no published allocation version).
- Revenue reaches projects/products/cost centres/branches only through dimensions posted on revenue lines (billing posts none, GAP-PAM-59), and customers through explicit links; invoice lines carry no item id, so product revenue from billing is not attributable (GAP-CST-07).
- Sale views read a two-year window (two resolves' worth of lines); large companies may hit the 50,000-line ceiling, in which case other-period columns are omitted with a note. Report latency on demo data 2-4 s.
- Products have no production quantity source; cost sheets need an entered quantity with evidence.
- No PDF export; CSV only. Not verified: PracAuth token mode, client data, Tally-authority companies in the browser.

## 7. For phase 06 (allocation engine and costing close)

- Plug the selected **published allocation version** into `profit_logic.build_report`: allocation output should be entries with an `allocated_overhead` bucket per row, and pool **offsets** (negative on the pool, positive on targets) filling `reconciliation.allocation.{transfers_out_of_pools, transfers_into_objects, net}` (must net to 0); set `fully_loaded_margin = margin_before_allocation - allocated_overhead` and record the run version in `meta.allocation`.
- Pools bucket today = portions naming a pool (`pools_awaiting_allocation`); phase 06's source-consumption ledger must consume these and pool source slices without double counting direct assignments.
- Cost sheets show "Allocated overhead: not available yet"; fill `allocated_overhead` in `profit_logic.cost_sheet`.
- Costing-period publication locks should freeze report inputs (rule versions, assignment versions) for closed periods; meta already lists them.
- Keep `/cost/profitability` (legacy allocated-cost) or replace the *Allocated cost* screen with the new allocation results.
