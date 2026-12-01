# Batch 124 — PracPulse Trial Balance

## Purpose

Batch 124 implements APP-14 **PUL-4 Trial Balance View** without touching deferred GOV-7.

PracLedger already exposed a period-movement trial balance. PracPulse now adds the reporting presentation required for financial analysis: opening position, period debit/credit movement, movement balance, closing position, drill-down and export.

## Calculation

For each posted-ledger account:

- Opening balance = cumulative debit − cumulative credit before `from_date`
- Period movement = period debit − period credit
- Closing balance = opening balance + period movement

The view independently totals:

- opening debit
- opening credit
- period debit
- period credit
- closing debit
- closing credit

The report is flagged balanced only when period debit equals period credit and closing debit equals closing credit.

## Grouping

Rows expose `group_key` using the account type so the Pulse presentation is grouped consistently while preserving account-level drill-down.

## API

- `GET /api/v1/pulse/trial-balance`
- `GET /api/v1/pulse/trial-balance.csv`

Both use the posted-ledger actuals already used by the other Pulse statements.

## UI

PracPulse adds a dedicated **Trial Balance** navigation item under the Statements feature.

The screen shows:

- opening Dr / Cr
- movement Dr / Cr
- closing Dr / Cr
- reconciliation status
- group
- account
- opening
- debit
- credit
- movement
- closing
- drill-down
- CSV export

Drill-down uses the existing Pulse source-document resolver.

## Migration

None.

## Validation

Focused tests verify:

- opening + movement = closing;
- period debit = period credit;
- closing debit = closing credit;
- unbalanced movement is flagged.

## Scope

No journal-posting, close, governance, or account-model semantics change in this batch.
