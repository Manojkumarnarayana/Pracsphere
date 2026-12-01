# Batch 128 — Statement Layout Completeness & Unmapped Account Integrity

## Purpose

Batch 128 completes the APP-14 statement-layout safety rule that no account balance may silently disappear from a reporting pack.

## Exact assignment rule

For every non-zero account relevant to the statement type, PracPulse now determines the matching presentation section.

An account must be either:

1. mapped to exactly one section; or
2. disclosed in the synthetic **Unmapped** section.

If an account matches multiple sections, pack generation fails because presentation would otherwise double-count the same balance.

## Statement scope

Completeness is evaluated against accounts relevant to the statement:

### Profit & Loss
- income
- expense

Balance-sheet accounts do not create false P&L unmapped warnings.

### Balance Sheet
- asset
- liability
- equity
- income
- expense

Income and expense are included because current-year earnings form part of the balance-sheet equation until year-end close.

## Unmapped presentation signs

Unmapped balances use the same presentation-sign convention as the default Pulse layouts:

### Profit & Loss
- income: positive
- expense: negative

### Balance Sheet
- asset: positive
- liability: negative
- equity: negative
- income: negative
- expense: positive

This means the synthetic Unmapped line participates correctly in statement totals.

## Pack contract

Statement packs now expose:

- `layout_complete`
- `unmapped_count`
- `unmapped_accounts`

Each unmapped account includes:

- account ID
- account code
- account name
- account type
- current amount
- comparative amount when applicable

The existing statement lines also include a synthetic:

`__unmapped__ / Unmapped`

line whenever unmapped balances exist.

## Comparative periods

Completeness covers both current and comparative periods.

An account that is unmapped only in the comparative period is still disclosed in `unmapped_accounts`.

## UI

Reporting Packs now display:

- **Layout complete** when no balances are omitted;
- **UNMAPPED: N** when mapping work remains;
- a warning explaining that the balances are included rather than dropped;
- an Unmapped Accounts detail table.

## Integrity relationship

Ledger-balance and balance-sheet-equation evidence remain part of every rendered pack. Batch 128 adds presentation completeness as a separate integrity dimension.

## Migration

None.

## Validation

Focused tests verify:

- unmapped P&L expenses are disclosed and included in totals;
- irrelevant balance-sheet accounts do not cause P&L warnings;
- balance-sheet unmapped liabilities retain correct presentation sign;
- multi-section account assignment is rejected.

## Scope

No accounting postings, close logic, source balances, governance or distribution semantics change.
