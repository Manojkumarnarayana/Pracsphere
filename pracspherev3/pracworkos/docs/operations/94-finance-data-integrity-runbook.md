# Finance Data Integrity Runbook

## Canonical ledger

Never create separate Income and Expense transaction tables.

Use `finance_transactions` with direction:

- INCOME
- EXPENSE
- TRANSFER_IN
- TRANSFER_OUT

## Transfers

Internal transfers must carry a transfer group identifier.

Cash-flow logic must exclude transfer directions.

## Currency

Do not sum unlike currencies.

A conversion requires:

- source currency,
- target currency,
- rate,
- rate source,
- effective timestamp/date.

PW-016 does not perform implicit FX conversion.

## Budget reconciliation

Budget actuals are derived from posted EXPENSE transactions.

When a budget appears incorrect, verify:

1. transaction status,
2. transaction direction,
3. currency,
4. date range,
5. category.

Do not patch a separate budget-spend value.

## Recurring Finance

Recurring generation is idempotent by definition ID + scheduled date.

Do not delete a GENERATED occurrence simply to create the same economic record again.

## Sensitive logging

Avoid logging:

- transaction descriptions where unnecessary,
- account labels,
- counterparties,
- balances,
- notes,
- investment values,
- loan values.

Prefer record IDs, workspace IDs, status and timestamps for operational diagnostics.
