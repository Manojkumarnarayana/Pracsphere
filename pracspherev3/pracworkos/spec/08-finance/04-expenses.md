# Expenses

## Purpose

Expenses provides structured analysis over outgoing money.

## Expense Categories

Potential:

- Housing
- Food
- Utilities
- Transport
- Health
- Education
- Shopping
- Entertainment
- Travel
- Insurance
- EMI/Loan
- Tax
- Subscriptions
- Family
- Other

## Core Metadata

Potential:

- merchant/payee
- category
- payment method
- reimbursable flag
- recurring flag
- tax-deductible flag where applicable
- receipt document
- notes

## Rule

Expense views should use canonical Transactions where the expense is a monetary transaction.

## Acceptance Criteria

- categories/payment methods are supported,
- receipts can link,
- recurring/reimbursable flags are supported,
- Expense views do not duplicate ledger records.
