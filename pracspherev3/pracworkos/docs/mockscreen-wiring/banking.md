# Banking workspace wiring audit (mocks 13.00 - 13.19)

Backend packages `backend/app/modules/banking_screens/` (auto-registered) and `backend/app/modules/banking_workspace/` (legacy ledger tables, extended),
frontend `frontend/web/src/domains/banking/` (moved from `webfrontend/` by the repo restructure).
Migrations: `backend/migrations/versions/20261008_banking_screens.py` (`banking_screens_0001`, down_revision `20260927_0030`) and
`backend/migrations/versions/20261009_banking_enrich.py` (`banking_enrich_0001`, down_revision `auth_session_org_0001`).

## Mock vs existing

| Mock | Before | Now |
|---|---|---|
| 13.00 Overview | legacy count-only overview | overridden: `GET banking-overview/summary` + **Savings & Goals** card (`bank-goals` CRUD) and **quick-action tiles** (Make Payment, Add Account, Transfer Money, Manage UPI, Pay Credit Card, Download Statement) |
| 13.01 Accounts | legacy tab + endpoints | full screen `AccountsPage` over `bank-accounts` (list/filters, summary KPIs, detail panel with linked documents, accounts-by-type donut, quick actions, create/edit/archive/set-primary) |
| 13.02 Transactions | legacy tab + endpoints | full screen `TransactionsPage` over `bank-transactions` (KPIs with period deltas, filters + quick filters + date range + amount band, tags/categories/reconciliation, bulk match, create/edit/delete, CSV export) |
| 13.03 Payments | missing (legacy "transfers") | new `payments` tab + resource + summary + mark-paid |
| 13.04 Cards | legacy tab + endpoints | full screen `CardsPage` over `bank-cards` (credit/debit, limits, utilization donut, due dates, pay bill, block/unblock, limit-change request -> Bank Requests) |
| 13.05 Loans | missing | new `loans` + summary + pay-emi |
| 13.06 Beneficiaries | legacy tab + endpoints | full screen `BeneficiariesPage` over `bank-beneficiaries` (type/verification/limit, summary donuts, verify, limit-checked transfer, payment history, increase limit) |
| 13.07 Statements | legacy tab + endpoints | full screen `StatementsPage` over `bank-statements` (account/card/loan tabs, import, request, download CSV, reminder, recent downloads + history) |
| 13.08 Reconciliation | legacy tab + endpoints | full screen `ReconciliationPage` (progress donut, account strip, statement matching / unmatched / manual / history tabs, auto-match, manual match/exclude, manual entry, export) |
| 13.09 UPI & Mandates | legacy "mandates" tab = standing instructions | new `upi-mandates` (UPI IDs / autopay / e-mandates) |
| 13.10 Fixed Deposits | endpoint only (`/deposits`), no tab | tab over legacy endpoint: list + create + **edit + delete** |
| 13.11 KYC & Compliance | missing | new `kyc-records` |
| 13.12 Bank Requests | missing | new `bank-requests` (generated BRQ numbers) |
| 13.13 Nominees | missing | new `nominees` |
| 13.14 Standing Instructions | endpoint only | tab over legacy endpoint: list + create + **edit + delete** |
| 13.15 Documents | endpoint only | tab with **Upload Document** (Files & Documents upload -> metadata stored on `/documents`), link existing, edit, download, delete |
| 13.16 Reminders & Alerts | missing | new `bank-alerts` + summary + mark-done/snooze |
| 13.17 Bank Contacts | missing | new `bank-contacts` + summary + log-activity |
| 13.18 Bank Reports | legacy "reports" placeholder | overridden: insights endpoint + saved report runs + generate + **CSV export** (insights and per saved run, built client-side from the API data) |
| 13.19 Settings | missing | new `banking-settings` |

Tab order follows the mock (Overview, Accounts, Transactions, Payments, Cards, Loans, Beneficiaries, Statements, Reconciliation, ...); the legacy
`BANKING_MODULE_KEYS` in `modules/banking/BankingPage.tsx` still claim the keys `standing-instructions`, `documents` and `settings`, so those three
registrations carry `override: true` (before this change they silently rendered the legacy page).

## Schema changes (`banking_enrich_0001`)

* `bank_accounts`: `branch, ifsc_code, account_holder, opened_on, nominee_name, is_primary`.
* `banking_transactions`: `category, tags (jsonb), is_transfer, recon_status (MATCHED/UNRECONCILED/PENDING/EXCLUDED), matched_with, reconciled_at`.
* `bank_cards`: `card_type, used_amount, daily_limit, billing_cycle, statement_date, due_date, due_amount, cardholder_name` (existing cards with a credit limit are backfilled to CREDIT).
* `bank_beneficiaries`: `beneficiary_type, upi_id, transfer_limit, limit_period, verification_status, added_on, linked_account_id`.
* `bank_statements`: `statement_kind (ACCOUNT/CARD/LOAN), delivery_status (AVAILABLE/PROCESSING), download_count, last_downloaded_at, card_id, loan_id`.
* `bank_document_references`: `account_id, file_name, media_type, size_bytes`.
* New tables (RLS via `screen_table`): `bank_goals`, `bank_activity_events` (statement/reconciliation history feed). Permissions `banking.goal.*`.
* Legacy enums extended: `AccountType` + `SALARY`, `RecordStatus` + `DORMANT`, `KYC_PENDING` (string columns, no DB constraint). Legacy `DocumentReferenceCreate/Read` accept the new optional document fields.

## Endpoints added (all under `/banking/workspaces/{workspace_id}`)

Earlier work: CRUD (list/create/stats/get/patch/delete/restore) for `loans`, `payments`, `upi-mandates`, `kyc-records`, `bank-requests`, `nominees`, `bank-alerts`, `bank-contacts`, `banking-settings`, `bank-reports`;
bespoke `GET banking-overview/summary`, `GET loans/summary`, `POST loans/{id}/pay-emi`, `GET payments/summary`, `POST payments/{id}/complete`, `GET bank-alerts/summary`,
`POST bank-alerts/{id}/mark-done|snooze`, `GET bank-contacts/summary`, `POST bank-contacts/{id}/log-activity`, `GET bank-reports/insights?months=`, `POST bank-reports/generate`.

This change (`ledger_router.py`, `ledger_service.py`, `ledger_schemas.py`), all permission-checked with the legacy `banking.<account|transaction|card|transfer|statement|reconciliation|deposit|mandate|document>.<read|manage>` keys:

* `bank-goals` CRUD (factory, `banking.goal.*`).
* `bank-accounts` (list, `summary`, get, create, patch, delete = archive, `{id}/set-primary`); delete archives because the legacy FKs cascade to transactions/statements.
* `bank-transactions` (list with q/account/kind/category/tag/recon/date/amount filters + categories/tags facets, `summary`, `export` CSV, create, patch, delete).
* `bank-cards` (list, `summary`, get with recent bill payments, create, patch, delete, `{id}/pay-bill`).
* `bank-beneficiaries` (list, `summary`, get with recent transfers, create, patch, delete = archive, `{id}/verify`, `{id}/transfer` with verification + limit checks; records a transfer and a ledger transaction).
* `bank-statements` (list, `summary`, create, `import`, `request` (PROCESSING statement + Bank Request), `reminder` (Bank Alert), patch, delete = archive, `{id}/mark-available`, `{id}/download` CSV + download event).
* `bank-activity?kind=A,B&limit=` (events), `bank-reconciliation/overview`, `bank-reconciliation/auto-match` (matches unreconciled lines to completed payments/transfers/finance entries within +-3 days, same amount, each source used once).
* `bank-documents?account_id=` (list with account labels), `PATCH|DELETE documents/{id}`, `PATCH|DELETE deposits/{id}`, `PATCH|DELETE standing-instructions/{id}`.
* Updates honour optimistic `version` (409 `VERSION_CONFLICT`) and ignore explicit `null` on NOT NULL columns.

## Skipped / gaps

* Savings goals are a banking entity (`bank_goals`); they are not linked to Finance-workspace goals.
* Expense breakdown groups by counterparty, not category (the overview query predates the transaction `category` column; the Transactions screen does use categories).
* Statement "Email Statement" and "Schedule Download" quick actions are not built (no email delivery / scheduler). Card and loan statements are stored records; their CSV download is a period summary, only account statements list transactions.
* Reconciliation matches against Banking payments/transfers and finance-linked transactions only; there is no bank-feed import or OCR. "Matched With" is the label of the matched record or the text entered for a manual match.
* Beneficiary/transaction/card avatars are initials badges (no logo assets). "More" overflow menus and the global Create menu are shared-shell items.
* Spend in the Transactions `Total Transfers` card counts outgoing (DEBIT) transfers only.
* Static antd `message` / `Modal.confirm` do not render under React 19 + antd 5 without the compat patch; the new/edited screens use `App.useApp()` through `withBankApp` (`ledger.tsx`). The untouched legacy-style pages (`PaymentsPage`, `LoansPage`, `ServiceScreens`, `ComplianceScreens`) still use static `message`.

## Integrator requests

* **`domains/kit/FormDrawer.tsx` is broken for every domain**: `FieldInput` ignores the `value`/`onChange` props that `Form.Item` injects, so typed values never reach the form store (valid input fails "is required", `defaultValue`s are not shown). Verified in the browser on the existing Payments page. The new Banking screens use `domains/banking/BankFormDrawer.tsx` (same API, binds correctly); `ResourcePage`-based pages (Payments, Loans, UPI, KYC, Requests, Nominees, Alerts, Contacts, Settings, Reports "Record Report") still go through the broken kit drawer until the kit is fixed (render the control element directly inside `Form.Item`, or forward `value/onChange/checked`).
* `alembic merge` heads: `banking_enrich_0001` chains off `auth_session_org_0001`; another agent already created `personal_banking_merge_0001`.
* Optional: add `<App>` to `AppProviders.tsx` so static antd toasts/confirms work everywhere under React 19.

## Tests

* `backend/tests/test_banking_screens.py` (17 tests, unchanged) and `backend/tests/test_banking_ledger.py` (18 tests: route table incl. static-before-id ordering and no collision with the legacy router, kind mapping, card display status, utilization/period maths, CSV formula-injection guard, auto-match candidate rules, schema validation, 422 route contract, stubbed `pay_card_bill`, beneficiary transfer rules/limit, null-ignoring + version-conflict update).
* End-to-end against the throwaway PostgreSQL (`pwtest`, migration applied, API on 8231): scripted API smoke (every new endpoint, 409/422 paths) and Playwright flows on Vite 5231 (create/edit/archive/delete for accounts, transactions, cards, beneficiaries, statements, deposits, standing instructions, documents incl. real file upload + download round trip, goals, reconciliation auto-match/manual match, transaction/report CSV export): 16/16 flows pass; `tsc -b` shows no errors under `src/domains/banking`; `vite build` succeeds.

## Visual fidelity pass (2026-10-22)

Page bodies of all twenty Banking screens were reworked against the mock PNGs (13.00-13.19). No routes, API calls, mutations or permission checks were removed.

* **Layout**: every banking page is now wrapped in `.bk-app` (`withBankApp`, `ledger.tsx`) with the 24px page gutter, which fixes the KPI row and side panels that ran past the right edge (registered pages are rendered without the shell's padding). Mock layout everywhere: KPIs and the main table in a left column, the details panel in a right column spanning both, then donut / list / quick-action cards underneath.
* **Shared banking pieces** (`domains/banking/ui.tsx`, `fidelity.css`): `BkKpis` (tinted tile, large lucide icon square, label-first for 13.00/13.01/13.04-13.06 and value-first for 13.02/13.03/13.07/13.08/13.18, arrow delta lines), `IconTile`, `CategoryPill`/`categoryStyle` (category icon + tint), `DirectionPill` (Credit/Debit/Transfer), `StatusPill`/`statusTone` (replaces the kit `StatusTag` on banking screens), `MiniTable` (side-panel tables), `splitAccountLabel`/`stripPrefix` (display-only cleanup of "HDFC Bank HDFC Bank Savings Account (XX4587)"). `QuickActionGrid` picks lucide icons from labels and has `row`, `stack` (13.00, 13.07) and `bar` (13.03) layouts; `MoreMenu` uses the lucide ellipsis; `Donut` gained a share-only legend; `ScreenHeading` only renders page actions (the mocks have no per-screen heading under the tab strip).
* **Tables** fit their column (no `scroll x: max-content`; kit `ResourcePage` tables are forced to 100% width in banking CSS), text cells wrap, amounts / dates / pills stay on one line.
* **Overview**: Quick Actions, Scheduled Payments and Savings & Goals in the right column; account rows with avatar, Primary pill and menu; Recent Transactions with category icon and pill (read from `bank-transactions`); income vs expense columns with a rupee axis; expense breakdown donut.
* **EntityScreen** (UPI & Mandates, KYC, Bank Requests, Nominees, Reminders, Bank Contacts, Settings) and **LegacyListScreen** (Fixed Deposits, Standing Instructions, Documents) preselect the first row so the details panel is filled, and show donut breakdowns; the legacy-list screens add derived cards (upcoming maturities / debits, recent uploads) and quick actions.
* **Payments** has its own Make Payment / Schedule Transfer / Pay Bill drawer (presets) next to the kit list; **Loans** adds the repayment progress block, EMI schedule table, portfolio donut and Add Loan / Pay EMI / Update Interest Rate actions. Pages that still used static antd `message` (Payments, Loans, Service screens) now use `useNotify`.

Backend (read side): `GET banking-overview/summary` now also returns `expense_categories` (this month's spend by transaction category), `recent_transactions[].category` / `is_transfer` and `accounts[].branch`, and `is_primary` honours the account's primary flag (falls back to the first account). Test: `test_overview_summary_carries_categories_and_transaction_category`. The page falls back to the counterparty breakdown when the field is absent (older server).

Left out (no data or model): bank / payee logos (initials badges instead), the motivational banner on 13.00, "Email Statement" and "Schedule Download" (no delivery / scheduler), amortization schedule and prepayment calculator (13.05), card-type and FD-vs-RD splits not stored as fields, period deltas where the summaries have no previous-period figure (shown as plain hints instead).
