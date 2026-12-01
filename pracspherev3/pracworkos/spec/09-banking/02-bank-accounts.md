# Bank Accounts

## Purpose

Bank Accounts stores user-managed references to bank accounts.

## Account Types

Potential:

- Savings
- Current
- Salary
- Cash Credit
- Overdraft
- Fixed Deposit
- Recurring Deposit
- NRE / NRO
- Joint Account
- Other

## Core Fields

- id
- workspace_id
- bank_name
- branch_name
- account_name
- account_type
- account_number
- masked_account_number
- currency
- IFSC / routing reference
- branch code/reference
- opening_date
- closing_date where applicable
- current_balance
- available_balance where available
- balance_as_of
- status
- nickname
- notes
- created_at
- updated_at

## Sensitive Display

Full account numbers should be masked by default.

## Status

Potential:

- Active
- Dormant
- Frozen
- Closed
- Archived

## Balance

Balance source must be traceable:

- manual
- imported statement
- bank integration
- reconciliation result

## Acceptance Criteria

- multiple account types are supported,
- account references are masked,
- balance timestamp/source are explicit,
- status lifecycle is defined,
- linked statements/transactions are supported.
