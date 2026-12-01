# Health Bills & Expenses

## Purpose

Health Bills & Expenses tracks healthcare costs at a lightweight health-record level.

## Core Fields

- id
- workspace_id
- expense_type
- provider/facility
- amount
- currency
- expense_date
- payment_method
- insurance_covered_amount where known
- reimbursement_status
- bill_document_id
- appointment/procedure link
- notes
- created_at
- updated_at

## Expense Types

Potential:

- Consultation
- Medicine
- Diagnostics
- Hospital
- Procedure
- Insurance
- Other

## Reimbursement Status

Potential:

- Not Applicable
- Not Claimed
- Claimed
- Partially Reimbursed
- Reimbursed
- Rejected

## Finance Boundary

Detailed accounting/financial reporting belongs to Finance.

Health retains the health-context cost record.

## Acceptance Criteria

- medical-cost context is supported,
- bill documents can link,
- insurance/reimbursement state is supported,
- Finance duplication is avoided.
