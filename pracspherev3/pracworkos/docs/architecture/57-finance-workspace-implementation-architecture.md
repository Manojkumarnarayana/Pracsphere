# Finance Workspace Implementation Architecture

PW-016 implements the canonical Finance workspace foundation.

## Canonical transaction ledger

`FinanceTransaction` owns monetary transaction records.

Income and Expenses are filtered views over the same transaction table. They are not duplicate ledgers.

Transaction directions:

- INCOME
- EXPENSE
- TRANSFER_IN
- TRANSFER_OUT

Transfers require a `transfer_group_id`.

Cash-flow reporting includes only posted INCOME and EXPENSE transactions, preventing internal transfers from being counted as economic income or expense.

## Money and currency

All monetary values use PostgreSQL NUMERIC / Python Decimal.

Every monetary record stores an explicit ISO 4217 currency code.

PW-016 does not silently aggregate or convert values across currencies.

Net worth and cash flow therefore return one result per currency.

## Budgets

Budget limits are definitions.

Actual spending is derived from posted canonical EXPENSE transactions matching:

- workspace,
- currency,
- budget date range,
- optional category.

No duplicate "budget expense" ledger exists.

## Investments

Investments store user/source holdings and dated valuation metadata.

PW-016 does not claim live market pricing. `current_value` and `valuation_date` are explicit source/user inputs until a later market-data integration is implemented.

## Loans

Loan records store:

- principal,
- outstanding amount,
- explicit currency,
- optional interest rate,
- optional next-payment amount/date,
- document references.

## Bills and subscriptions

Finance Bills own scheduled financial obligations.

A paid bill may reference a canonical Finance Transaction. The bill is contextual scheduling data and does not duplicate the payment transaction.

## Goals and savings

Finance Goals store target/current amounts and optional target dates.

## Assets, liabilities and net worth

Balance items are classified as ASSET or LIABILITY.

Net worth is:

`assets - liabilities`

and is returned separately for each currency.

No hidden FX conversion occurs.

## Recurring Finance

Recurring definitions support:

- INCOME
- EXPENSE
- BILL

Frequencies:

- WEEKLY
- MONTHLY
- QUARTERLY
- YEARLY

Each definition + scheduled date has a unique recurring occurrence, making generation idempotent.

Generated Bills or Transactions become independent canonical Finance records.

## Financial Calendar

The Finance calendar derives events from:

- bill due dates,
- loan payment dates,
- Finance goal target dates,
- recurring Finance next-due dates.

Global Today and Global Calendar receive permission-safe references to these canonical Finance records.

## Privacy

Finance global reference summaries intentionally omit:

- amounts,
- account labels,
- counterparties,
- notes,
- balances.

Full details are returned only through authorized Finance APIs.

## Cross-domain ownership

Other domains may reference Finance Transactions, but they do not create separate canonical copies of the same economic event.

Examples:

- Health Bill -> Finance Transaction
- Personal Finance lightweight planning -> Finance record
- Banking Transaction mapping -> Finance Transaction in the later Banking batch.
