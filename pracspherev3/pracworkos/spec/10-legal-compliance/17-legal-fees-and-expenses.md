# Legal Fees & Expenses

## Purpose

Legal Fees & Expenses tracks matter/compliance-related costs.

## Core Fields

- id
- workspace_id
- matter_id where applicable
- obligation_id where applicable
- expense_type
- payee
- amount
- currency
- expense_date
- status
- invoice/receipt document
- finance_transaction_id where linked
- notes
- created_at
- updated_at

## Expense Types

Potential:

- Professional Fee
- Court Fee
- Filing Fee
- Stamp Duty
- Travel
- Copying/Certification
- Notary
- Government Fee
- Other

## Finance Integration

Legal retains context; Finance owns the canonical financial transaction where synchronized.

## Acceptance Criteria

- matter/compliance linkage is supported,
- receipt/invoice can link,
- Finance linkage avoids duplication,
- category reporting is supported.
