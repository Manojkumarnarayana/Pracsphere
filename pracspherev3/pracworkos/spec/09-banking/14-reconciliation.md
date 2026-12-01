# Reconciliation

## Purpose

Reconciliation confirms consistency among statement data, Banking Transactions and related Finance records.

## Reconciliation Types

Potential:

- Statement Balance Reconciliation
- Transaction Matching
- Finance Link Reconciliation
- Transfer Pair Reconciliation
- Opening/Closing Balance Check

## Reconciliation Status

- Unreconciled
- Partially Reconciled
- Reconciled
- Exception
- Ignored

## Statement Balance Check

Where possible:

```text
Opening Balance
+ Credits
- Debits
= Expected Closing Balance
```

Expected closing balance should match statement closing balance within defined precision/tolerance.

## Exceptions

Potential:

- missing row
- duplicate row
- unmatched transaction
- balance mismatch
- wrong account
- date ambiguity
- currency mismatch

## Acceptance Criteria

- reconciliation is traceable,
- mismatches are surfaced,
- manual resolution requires notes where appropriate,
- Finance linking does not duplicate economic events.
