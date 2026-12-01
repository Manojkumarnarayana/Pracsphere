# Investments

## Purpose

Investments tracks holdings and investment performance.

## Investment Types

Potential:

- Stocks
- Mutual Funds
- SIPs
- ETFs
- Bonds
- Fixed Deposits
- Recurring Deposits
- Gold
- Other Investments

## Core Fields

- id
- workspace_id
- investment_type
- name
- symbol/reference where applicable
- account/platform
- invested_amount
- current_value
- currency
- quantity
- average_cost
- start_date
- maturity_date where applicable
- status
- documents
- notes
- created_at
- updated_at

## Transactions

Investment buys/sells/contributions may link to Finance Transactions.

## Performance

Potential derived values:

- absolute return
- return %
- realized gain/loss
- unrealized gain/loss

Formula/source must be explicit.

## Market Data

External market prices, if integrated later, must include:

- provider
- timestamp
- currency
- stale-data handling

## Acceptance Criteria

- multiple investment types are supported,
- invested/current values are explicit,
- holdings can link to transactions,
- performance formulas are reproducible,
- market data source/time is traceable.
