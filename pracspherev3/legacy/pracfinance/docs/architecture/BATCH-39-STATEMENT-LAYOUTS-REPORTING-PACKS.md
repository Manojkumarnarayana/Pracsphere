# Batch 39 — Versioned Financial Statement Layouts & Reporting Packs

## Objective

Turn PracPulse statements into governed, reproducible reporting outputs without creating a second accounting ledger.

Batch 39 introduces versioned statement presentation definitions and comparative reporting packs backed exclusively by posted PracLedger journals.

## Persistent model

Migration `023_pulse_statement_layouts.sql` adds:

- `pulse_statement_layouts`
- `pulse_statement_layout_versions`

A layout identifies:

- organisation and legal entity;
- stable code and display name;
- statement type: `profit_and_loss` or `balance_sheet`;
- active version;
- active status.

Each version stores an immutable JSON definition containing ordered statement sections.

A section has:

- stable key;
- display label;
- mapped account types and/or explicit account IDs;
- presentation sign: `natural` or `invert`.

Duplicate section keys, account-type mappings and explicit-account mappings are rejected within a version.

## API

Batch 39 adds:

- `POST /api/v1/pulse/statement-layouts`
- `GET /api/v1/pulse/statement-layouts`
- `POST /api/v1/pulse/statement-layouts/{layout_id}/versions`
- `GET /api/v1/pulse/statement-layouts/{layout_id}/versions`
- `GET /api/v1/pulse/statement-packs/{layout_id}`

Creating a new version advances `active_version`; prior versions remain available.

The pack endpoint accepts an optional explicit version so historical presentation semantics are reproducible.

## Reporting pack

A generated pack contains:

- layout identity and version;
- statement type;
- current report dates;
- optional comparative dates;
- functional currency;
- accounting basis;
- generation timestamp;
- section-level current value;
- comparative value;
- variance;
- variance percentage;
- current and comparative totals;
- ledger integrity result;
- balance-sheet integrity result.

Profit-and-loss layouts use the selected date range. Balance-sheet layouts calculate cumulative posted balances through the selected as-of date.

## Accounting rules

No report balance is persisted.

Every report value is derived at request time from posted journals and journal lines.

Natural signs follow ledger semantics:

- assets and expenses: debit minus credit;
- liabilities, equity and income: credit minus debit.

A layout may invert a section for presentation/subtotal purposes.

## Security

Existing permissions apply:

- `pulse.view` for reads and generated packs;
- `pulse.manage` for layout and version creation.

The central authorization resolver now derives legal-entity scope from statement-layout IDs used in layout-version and report-pack URLs. This prevents a layout ID from bypassing entity-scoped authorization.

## PracPulse UI

A new **Reporting** workspace supports:

- listing versioned statement layouts;
- creating a default P&L or balance-sheet layout;
- selecting active layout versions;
- generating current/comparative reporting packs;
- viewing section variances and integrity status.

Default P&L presentation uses revenue less expenses.

Default balance-sheet presentation uses assets less liabilities, equity and accumulated earnings so the total acts as a presentation-level equation check.

## Acceptance

Batch 39 is accepted when:

1. layout definitions are versioned rather than overwritten;
2. previous versions remain queryable;
3. generated packs identify the exact layout version;
4. comparative values and variances derive from the same layout semantics;
5. report values read posted ledger actuals only;
6. statement-layout resources are legal-entity scoped by backend authorization;
7. ledger and balance-sheet integrity evidence travels with the pack.
