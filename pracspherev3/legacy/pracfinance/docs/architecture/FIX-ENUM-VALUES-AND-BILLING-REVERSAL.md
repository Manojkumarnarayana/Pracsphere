# Fix: enum values, the posting import allow-list and the legacy billing reversal

Date: 2026-10-19. Three pre-existing defects left open by `FIX-REVERSED-JOURNAL-BALANCES.md`. Each was confirmed by a failing test before it was fixed.

## 1. Enum columns stored the member name (GAP-PLAT-01)

`Enum(SomeEnum, native_enum=False)` without `values_callable` makes SQLAlchemy write and expect the member *name* (`'DRAFT'`); every migration's CHECK
constraint lists the *value* (`'draft'`). On PostgreSQL the insert fails the CHECK (the API answered 409 `integrity_conflict` for `POST /api/v1/group/groups`
and `POST /api/v1/plan/versions`), and a row written by SQL with the right value cannot be loaded (`LookupError: 'archived' is not among the defined enum
values`). The legacy suite never writes to PostgreSQL, so it never showed.

`connect`, `bank`, `payables`, `close` and `expenses` had been fixed one by one. The 13 columns left are now declared with `app.db.base.ValueEnum` (the
existing helper: `native_enum=False`, `values_callable`, `validate_strings=True`):

| Module | Columns |
| --- | --- |
| assets | `asset_classes.depreciation_method`, `assets.status` |
| cash | `cash_transactions.transaction_type`, `cash_transactions.status` |
| cost | `allocation_runs.status` |
| flow | `forecast_scenarios.status`, `forecast_items.direction`, `recurring_forecast_rules.direction` |
| group | `reporting_groups.status`, `elimination_entries.status` |
| inventory | `inventory_movements.movement_type` |
| plan | `plan_versions.status` |
| tax | `tax_codes.direction` |

No other model declares an enum column any other way (`accounting`, `billing` and `security` already use `ValueEnum`).

Dev database (read-only SELECTs, 2026-10-19): all 12 tables are empty, so no row holds an upper-case name and no data migration is needed. The CHECK
constraints on dev match the migrations.

Tests:

- `tests/pam/unit/test_fix_enum_values.py` UT-FIX-ENUM-01 imports every `models.py` and fails if any enum column stores names; UT-FIX-ENUM-02 pins the
  bind/result processing of the group and plan status.
- `tests/pam/technical/test_fix_enum_values.py` TT-FIX-ENUM-01 compares every ORM enum value with its table's CHECK on a migrated database; TT-FIX-ENUM-02
  loads and updates rows written by SQL.
- `tests/pam/technical/test_fix_reversed_journal_balances.py` TT-FIX-REV-04 now builds the reporting group through the PracGroup API (create, member, account
  maps, activate, consolidated trial balance) instead of SQL; the new TT-FIX-REV-07 runs a plan version through the PracPlan API (create, lines, submit,
  approve by another user, freeze, list) and checks plan-vs-actual actuals after a reversal (Sales 1,000, Receivables 1,000).

Before the fix UT-FIX-ENUM-01/02, TT-FIX-ENUM-01/02 and TT-FIX-REV-04/07 failed; after it all pass.

## 2. TT-PAM-016-13: the `accounting.posting` import allow-list

TT-PAM-016-13 asserted that `app/modules/automate/vouchers/posting.py` is the only module importing `app.accounting.posting`. Feature Upgrade 1 added three
more, so it failed on `main` (confirmed: "Left contains 3 more items"). `received_now` and `tally_receipts` do not import it: they post through
`billing.invoicing_service`, which uses the ledger engine (`accounting.service.post_journal`) like the rest of PracBilling.

Each new importer was reviewed:

| Module | Calls | Lines |
| --- | --- | --- |
| `bank/bounce_service.py` (FU1-05) | `post_entry` (park a returned cheque in suspense; book the bank charge) | two lines, Dr = Cr = the amount |
| `bank/suspense_service.py` (FU1-03) | `post_entry` (suspense reclass), `reverse_entry` (undo a clear or a receipt) | two lines, Dr = Cr |
| `billing/receivables_health_service.py` (FU1-07) | `post_entry` (small-balance write-off), `reverse_entry` (undo) | two lines, Dr = Cr |

None writes, updates or deletes a journal itself, or sets a journal status; `post_entry` goes through `post_journal` (balance, period and account checks) and
`reverse_entry` checks `accounting.reverse`, links `reversal_of_id` and marks the original `reversed`. No importer needed fixing. The test now holds a reviewed
`POSTING_CALLERS` list and, for every listed caller, asserts that it builds no `Journal`/`JournalLine`, runs no SQL against `journals`/`journal_lines` and
sets no `JournalStatus` itself. A new caller fails the test until it is reviewed and listed.

## 3. PracBilling voids reversed a journal without marking it (GAP-BIL-08, migration 149)

`invoicing_service.reverse_journal` (used by `cancel_invoice`, `void_credit_note` and `void_receipt`) posted a mirror journal through `_post` and nothing else:
the original stayed `posted`, the mirror had no `reversal_of_id`. Each pair still netted to nothing in the balances (both `posted` count), but nothing showed the
journal had been reversed, so `reverse_entry` accepted it and reversed it a second time, and the other order was worse: voiding an invoice whose journal had
already been reversed in the ledger posted a third journal (confirmed: TT-FIX-BVR-04 got 200 and a second reversal). The void also committed the reversal before
the document changed (`_post` committed), so a later failure left a reversed journal under a live document.

The fix:

- `app/accounting/posting`: `reverse_entry`'s body is now `_reverse(...)`, shared by `reverse_entry` (unchanged: needs `accounting.reverse`) and the new
  `reverse_for_document_void(...)`, which applies the same rules (reason, the original locked, a reversal or a non-`posted` journal refused, mirror posted
  through `post_entry` with `reversal_of_id`, original marked `reversed`, idempotent on the key) without the `accounting.reverse` check.
- `invoicing_service.reverse_journal(session, journal_id, source_type, effective_date, reason)` calls it with the same source (`billing.<doc>-void`,
  source id = the original journal) and key (`<source_type>:<journal id>`) as before, inside the caller's transaction (`commit=False`); the callers commit
  once at the end, so the document and its reversals commit or roll back together. A refusal becomes a `BillingError` (409: "The ledger journal cannot be
  reversed: Only a posted journal can be reversed").
- Permissions: the void routes still need `billing.post` only (the middleware's `("billing", "void", "POST")`). Requiring `accounting.reverse` would have
  taken voids away from every billing user who has always had them; `reverse_for_document_void` is the narrow exception, and TT-PAM-016-13 fails if any module
  but `invoicing_service` calls it. `invoicing_service` is now on the reviewed `POSTING_CALLERS` list.
- Balances: each journal of a pair is counted exactly once either way (`BALANCE_AFFECTING_STATUSES` = posted, reversed); no figure moves.
- `void_receipt` still hard-deletes the receipt's `receipt_allocations` rows (unchanged, out of scope).

Migration `149_billing_void_reversal_links.sql` (re-runnable) links the pairs the old helper left: a `billing.invoice-void` / `billing.credit-note-void` /
`billing.receipt-void` journal whose source is the original, keyed `<source_type>:<original id>`, same company, neither journal part of a reversal, no other
reversal of the original, and lines that are exactly the opposite of the original's on every account. It sets the mirror's `reversal_of_id` and marks the
original `reversed`.

Dev database (read-only SELECTs, 2026-10-19): 416 unlinked void pairs, both journals `posted` (104 `billing.invoice-void`, 312 `billing.receipt-void`, no
credit-note voids), all in synthetic `IT Org it-*` organisations created 2026-10-09..16 by legacy integration test runs that were pointed at the dev database;
none belongs to a real company (NIVAH has none). No journal on dev is `reversed` and none has `reversal_of_id`. Not applied to dev. To apply it:

    cd backend; $env:PRACFINANCE_DATABASE_URL = "postgresql+asyncpg://pracfinance:pracfinance@127.0.0.1:5440/pracfinance"; .venv\Scripts\python -m scripts.pam_install migrate --only 149_billing_void_reversal_links

Tests (`tests/pam/technical/test_fix_billing_void_reversal.py`, a maker with `billing.view`, `billing.manage`, `billing.post` only):

- TT-FIX-BVR-01 invoice void: original `reversed`, one linked mirror, AR 0, a later `reverse_entry` refused, still counted once.
- TT-FIX-BVR-02 receipt void with an allocation and a later advance application: the receipt journal and the application journal each reversed once and
  linked, invoice balance back to 1,000, Bank and Advances 0.
- TT-FIX-BVR-03 credit-note void.
- TT-FIX-BVR-04 a void after a ledger reversal is refused (409) and the invoice stays live.
- TT-FIX-BVR-05 migration 149 links an old-style pair, leaves a non-mirror alone, runs twice, moves no balance.
- TT-FIX-REV-06 now asserts the linked pair and the refused second reversal.

Before the fix TT-FIX-BVR-01..05 failed; after it they pass.
