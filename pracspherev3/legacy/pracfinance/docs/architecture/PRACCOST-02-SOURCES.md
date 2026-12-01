# PracCost phase 02 - canonical transaction sources and cost basis

Status: built 2026-10-23 on branch `praccost` (worktree `D:\pracspherev3-cost`), uncommitted. Prompt: `prompts/praccost/02-TRANSACTION-SOURCES-AND-COST-BASIS.md`. Not accepted (spec/00): the evidence below covers the throwaway database only. Phase 03 (assignments) has not started.

## 1. What phase 02 delivers

| Area | Built |
|---|---|
| Source lines | `modules/cost/sources.py`: every balance-affecting PracLedger line of the company (`journal_in_ledger`, so a journal and its reversal both count and net across dates) and every line of the Tally local database (`pam_tally_source_vouchers`), read live; nothing is copied. |
| Identity and revision | Ledger: `journal_lines.id` + `source_hash` (SHA-256 of line, journal, account, amounts, dimension set, journal status, date, currency, reversal links). Tally: `tally:<clone row id>:<ledger>` + hash of guid, AlterID, ledger, amount, date, cancelled, present. `POST /sources/verify` answers `current` / `changed` / `missing` for stored references. |
| Document linkage | `modules/cost/documents.py`: an explicit registry from journal `source_type` to the document table (invoice, credit note, receipt, write-off, supplier bill, debit note, supplier payment, expense claim, stock movement, asset, depreciation run, cash transaction/count, PAM voucher, bank suspense clearing), each a company-scoped query. A reversal resolves through `reversal_of_id`. No amount or narration matching anywhere. |
| Party, quantity, currency | Party from the document header. Quantity/UOM only where the journal is the movement of one item (inventory). Transaction amount always; base amount only when the journal currency is the company's functional currency. |
| Cost basis | `modules/cost/basis.py` (pure) + `basis_policy.py`: versioned policy (draft / published / superseded, `effective_from`, frozen by triggers), rules by account, account type, journal source type or account + source type; treatments cost, revenue, exclude (with reason), stock purchase, stock consumption; inventory basis consumption or purchase. Defaults by account type when no version applies. |
| Element and coverage | Each cost line gets the phase 01 element mapping in force on its date (`elements.classify`); coverage by count **and** amount: mapped, unclassified, excluded element. |
| Source authority | `cost_source_authorities` + `modules/cost/authority.py`: PracLedger or Tally local database per company, data type (cost, revenue) and date range; overlap refused under an advisory lock; no row = PracLedger. |
| Dedupe | Explicit cross-source links only: a PAM voucher's `pam_tally_vouchers` row (synced, `tally_guid` = clone `guid`, same connector) and an accepted `billing_tally_receipt_proposals` row (clone voucher -> receipt -> journal). The copy outside the book of record is `duplicate`; an unlinked line outside it is `outside_authority`; neither is counted. |
| Search and totals | `GET /sources/lines`: dates, account, source, source type, basis, coverage, status, element, cost object, party, text, document type; server pagination; totals over every filtered line (independent of the page): debit/credit, counted cost/revenue/excluded, by authority status, coverage, excluded by reason, unconverted by currency; meta: company, currency, period, source basis, freshness (last posting, last Tally sync), policy and mapping versions used. |
| Drill-down | `GET /sources/lines/{id}`: the line, every line of its journal (classified), the original or reversal journal, the document header and the document's lines (marked as context, not lineage). Tally: every entry of the voucher and the linked journal. |
| Targets | `GET /targets?kind=`: `sale` (posted invoices; revenue from the ledger, credit notes from their journals, charges and round-off shown apart), `sale_line` (invoice lines; document taxable amount less credit-note lines that name them), `project`, `product`, `customer`, `cost_centre`, `branch` (cost objects with today's usability), `pool`. Each with `revision_hash`, `targetable` and a reason. |
| UI | `apps/cost`: new nav group "Sources" with **Cost sources** (`features/sources/SourcesPage.tsx`) and **Cost basis** (`features/basis/CostBasisPage.tsx`, policy versions + book of record). |

## 2. Decisions (delegated small choices)

1. **Source lines are read live, not stored.** A copy would need its own freshness and reconciliation; posted lines are immutable and the clone is already a local copy. Phase 03 stores the line id + `source_hash` with an assignment and uses `/sources/verify`.
2. **Line-level lineage is reported unavailable, not invented.** No module records which document line a journal line came from (billing and payables net per account; expense claims post one line per claim line but store no link). Lines carry `line_lineage.status = unavailable` with the reason; the drill-down shows document lines as context only. A stock movement is the one explicit case (`document_single_item`). Adding a lineage column to `journal_lines` would change every posting caller and is out of this phase (gap below).
3. **Sale-line revenue is the document line's taxable amount** (`amount_basis: document_line`), less credit-note lines whose `source_line_id` names it. Sale revenue is read from the ledger (`amount_basis: ledger`). The difference (freight/other charges, round-off) is shown as `charges_and_round_off`, never spread over lines. A credit note by amount reduces the sale only.
4. **Defaults by account type** (income = revenue, expense = cost, balance-sheet = excluded `balance_sheet`) apply before any policy is published. They already make bill + payment, invoice + receipt, capitalisation, recoverable GST and prepayments count correctly; rules add explicit reasons and the cases the account type cannot see.
5. **Rule precedence** is account + source type > account > source type > account type; the unique key forbids two rules of the same specificity, so row order never matters.
6. **Inventory basis is a version setting** (`consumption` default, or `purchase`) acting on accounts marked `inventory_purchase` / `inventory_consumption`; exactly one of the two counts.
7. **No FX conversion.** The suite has no `exchange_rates` table or FX policy and journals carry no rate. A line in another currency keeps its transaction amount, gets `base_amount = null`, `fx_status = rate_unavailable`, is not assignable and sits in `totals.unconverted` (cost/revenue legs only), outside the counted totals.
8. **Authority data types are `cost` and `revenue`.** A line's data type follows its basis (revenue lines use `revenue`, every other line `cost`, including excluded legs). No row = PracLedger, the only posting source; choosing Tally makes Tally lines count but they stay non-assignable.
9. **Tally lines are never assignable in phase 02** (`not_assignable_reason` says why). A Tally line is a voucher's net on one ledger; the clone keeps no line identity and drops cost-centre, bill and inventory allocations. A Tally ledger reaches an account only through the person-confirmed `pam_tally_ledger_map`; an unmapped ledger is excluded as `tally_ledger_unmapped`.
10. **Assignable** (for phase 03) = counted in its book of record, basis cost, functional currency, journal neither reversed nor a reversal.
11. **Status words for people**: "Counted", "Duplicate", "Not the book of record", "Cancelled in Tally", "Deleted in Tally"; "Left out" for excluded; no internal codes on screen.
12. **Read-only POST**: `POST /sources/verify` carries a list, so it is POST but needs only `cost.view` (`authorization_enforcement.permission_for_request`). Policy and authority writes need `cost.manage`. No new permission codes.
13. **Decimals are strings on the wire**: the phase 02 router serialises every `Decimal` with `format(value, "f")` (FastAPI would otherwise emit floats for plain dicts).
14. **Search ceiling**: one search reads at most 50,000 lines and a range of at most two years; beyond that the API asks to narrow the filters (422). Filtering is done in Python after one scoped query so that totals and rows always use the same rules.
15. **Migration number 180** follows 179 (built as 201 on the branch; both renumbered at the merge, `PRACCOST-MERGE.md`).

## 3. Source survey (what exists, 2026-10-23)

| Journal `source_type` | `source_id` | Lines | Document |
|---|---|---|---|
| `billing.invoice` | invoice id | netted per account: Dr AR, Cr revenue (= subtotal incl. charges and round-off), Cr tax heads, Cr TCS | `invoices`, lines `invoice_lines` |
| `billing.credit-note` | credit note id | Dr revenue (taxable), Dr tax, Cr AR | `credit_notes`, lines `billing_line_items` (`source_line_id` -> invoice line) |
| `billing.receipt`, `billing.receipt-application` (`<receipt>:<uuid>`), `billing.write-off` | document id | settlement legs only | `receipts`, `billing_invoice_write_offs` |
| `billing.*-void`, `automate.voucher.reversal`, `bank.suspense-clear-reverse`, test reversals | original journal id or composite | mirror of the original | via `reversal_of_id` |
| `billing.credit-note-allocation` | random id | AR to AR | none (no adaptor; shown as "no originating document") |
| `payables.bill` | bill id | one expense line per bill (incl. non-recoverable tax), recoverable tax lines, Cr AP | `supplier_bills` (+ `supplier_bill_lines`; no account/item/uom per line) |
| `payables.debit-note`, `payables.payment-allocation` | document id | | `debit_notes`, `payment_allocations` |
| `expenses.claim`, `expenses.reimbursement` | claim id | one line per claim line (no stored link) / payable to bank | `expense_claims` |
| `inventory.movement` | movement id | two lines (inventory and COGS or counter) | `inventory_movements` + item unit |
| `assets.capitalisation` / `disposal` / `impairment` (`<asset>:<date>`) / `depreciation_run` | | depreciation aggregated per account pair | `assets`, `depreciation_runs` |
| `cash.transaction`, `cash.count-adjustment` | document id | | `cash_transactions`, `cash_counts` |
| `automate.voucher` | voucher id or `<id>:r<n>` | one line per voucher line, with dimensions | `pam_vouchers` (revision checked: `revised` when the voucher moved on) |
| `bank.suspense-*` | clear id | | `bank_suspense_clears` |

Only PracAutoMate vouchers post dimensions (GAP-PAM-59). No module stores an exchange rate.

## 4. API (`/api/v1/cost`, company from `legal_entity_id` or `X-Legal-Entity-Id`)

| Method | Path | Permission |
|---|---|---|
| GET | `/sources/lines?from_date&to_date&account_id&source&source_type&basis&coverage&status&element_id&object_id&party&q&document_type&page&page_size` | `cost.view` |
| GET | `/sources/lines/{line_id}` | `cost.view` |
| POST | `/sources/verify` `{refs:[{source, line_id, hash}]}` (read-only) | `cost.view` |
| GET | `/targets?kind=sale|sale_line|project|product|customer|cost_centre|branch|pool&q&invoice_id&from_date&to_date&page&page_size` | `cost.view` |
| GET | `/cost-basis/vocabulary`, `/cost-basis/versions`, `/cost-basis/versions/{id}` | `cost.view` |
| POST/PUT | `/cost-basis/versions` (open draft, 201 / 200 when one is open), `/versions/{id}` (save rules, `revision`), `/versions/{id}/publish`, `/versions/{id}/discard` | `cost.manage` |
| GET | `/source-authorities?include_inactive` | `cost.view` |
| POST/PATCH | `/source-authorities` (201, 200 replay), `/source-authorities/{id}` (`revision`), `/source-authorities/{id}/deactivate` | `cost.manage` |

Errors: platform envelope, codes `not_found`, `conflict` (overlap, published version), `revision_conflict`, `validation_failed`, `period_locked`, `permission_denied`. Another company's line or document answers 404 / "missing" / is absent from lists and totals.

## 5. Data model (migration 180, additive, re-runnable)

`cost_basis_policy_versions` (one draft per company, unique version number, `inventory_basis`, frozen settings once published), `cost_basis_policy_rules` (target CHECKs: at least one target, account type alone, reason exactly when excluded; unique per version + target; frozen by trigger), `cost_source_authorities` (range CHECK, active flag, revision). Audit actions: `cost.basis.draft|save|publish|discard`, `cost.authority.create|update|remove`. Longest new identifier: 48 characters. Re-applying the file to a migrated database is a no-op (checked).

## 6. Evidence

Throwaway database `pracfinance_cost_test` (127.0.0.1:5440) only, 2026-10-23.

- Pure: `tests/test_cost_sources.py` UT-COST02-01..11 (basis defaults, precedence independent of order, inventory basis, signs, rule validation, Tally netting and signs, authority and overlap, hashes, version for date, totals, document registry incl. company scoping of every adaptor): 11 passed; with `test_cost_foundation.py` and `test_cost.py`: 22 passed.
- DB-backed: `tests/pam/technical/test_praccost02_sources.py` TT-COST02-01..11, through the real billing API, payables services and `post_entry`/`reverse_entry`:
  01 bill + payment counted once, document and party by source, lineage unavailable, explicit reasons after publishing a policy; 02 mixed tax (ITC vs non-ITC) deterministic; 03 original/reversal across September/October, hash `changed`, drill-down with both journals; 04 credit note by line reduces that sale line and the sale, credit note by amount only the sale, ledger revenue = net sale revenue; 05 policy versions by date, consumption vs purchase basis, a draft classifies nothing, stale revision 409, invalid rule 422, publishing before the version in force refused, frozen rules (trigger), audit; 06 missing document visible, no-document journals, USD line unconverted and outside the totals, verify `missing`/`current`; 07 PAM voucher and its Tally copy counted once under PracLedger and under Tally authority, Tally-only voucher outside the book of record, Tally alteration `changed`, deletion `missing`; 08 authority overlap refused, concurrent overlapping creates (one 201, one 409), retry 200, stale revision 409, viewer read-only, audit; 09 another organisation sees no rows, totals, details, verifications or targets and cannot use the company header; 10 totals identical on every page and equal to the sum of all rows, element/coverage filters, coverage by count and amount, inverted range 422; 11 targets for cost objects (future validity not targetable), voided sale not targetable, unknown kind 422, pools.
  Combined run with TT-COST01-01..09: **20 passed** (204 s).
- Legacy suite `pytest tests --ignore=tests/pam`: 519 passed / 56 failed; the 56 are identical to the phase 01 run (53 Pulse auth + 3 `test_pulse.py`); +11 are UT-COST02. (A run while the throwaway database was dropped skips 28 billing integration tests; the figures above are with it present.)
- PAM unit tier `tests/pam/unit`: 2535 passed, 1 skipped (unchanged).
- `check_route_permissions`: passed. `check_migrations.py`: at the time only the expected gap 157..199 (the branch numbered PracCost 200, 201); contiguous after the merge renumbering.
- `pnpm --filter @pracfinance/cost build`: passed.
- UI, end to end against the real API (8055 + `vite preview` 5500), demo data from the billing API, payables services, posting services and the clone tables (demo identities): Cost sources for September-October (23 lines; cost 64,200 = freight 12,000 + rent 45,000 + packing 7,200 with the duplicated rent reversed; revenue 77,000 = 80,000 - credit note 3,000; 2 duplicates, 2 outside the book of record; 1 USD line unconverted), cost-only filter, bill line detail (element, policy, book of record, document lines), reversed rent with its original journal, Tally lines, no-rate filter, party filter, credit-note detail with its document lines, Cost basis v1, a new draft with a journal-source rule saved and discarded, adding Tally as book of record for cost (cost then 32,200 = Tally-only 25,000 + Tally copy 7,200; the ledger copy a duplicate), the overlap refusal message, removal, 390 px with no page overflow on both pages. No money serialised as a float. Only console error: the deliberate 409 of the overlap check. Screenshots were looked at.
  Bugs found by that run and fixed: money as JSON floats; the "no exchange rate" bucket netting both legs to zero; filter labels inline with their inputs; "No originating document" printed twice; title-cased labels in the detail; a meaningless summed amount on "Left out of costing" (now a line count by reason); the amount column cut off at 390 px.

## 7. Not done / limits (for later phases)

- No explicit journal-line -> document-line lineage exists in the suite (GAP-CST-04). Assignments in phase 03 must assign ledger lines (or split them) and may *reference* a sale line, never infer it.
- Tally: no line identity, allocations dropped by the clone, ledgers reach accounts only through the confirmed ledger map, item-invoice legs may be missing; Tally lines are never assignable (phase 07).
- No FX: foreign-currency lines are visible but unconverted (GAP-ACC-03 still open).
- Only PAM vouchers post dimensions, so object filters find little else (GAP-PAM-59).
- Credit-note allocation journals (`billing.credit-note-allocation`) have no document link (their `source_id` is not a document id).
- Expense-claim party is the claimant id (no name resolution).
- Search is capped at 50,000 lines / two years per request; classification runs in Python after one scoped query.
- Management adjustments (assignments, splits) are not part of this phase; every figure here is an accounting actual.
- Not verified: live Tally, PracAuth token mode (header auth only), client-company data (only throwaway data).
