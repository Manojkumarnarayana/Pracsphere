# Bank Statements

## Purpose

Statements stores bank statement periods and imported statement files.

## Statement Fields

- id
- workspace_id
- bank_account_id
- period_start
- period_end
- statement_date
- opening_balance
- closing_balance
- currency
- source_type
- document_id
- import_batch_id
- parse_status
- reconciliation_status
- created_at
- updated_at

## Source Types

Potential:

- PDF Upload
- CSV Upload
- XLS/XLSX Upload
- OFX/QIF where supported
- Bank Integration
- Manual

## Parse Status

Potential:

- Uploaded
- Parsing
- Parsed
- Partially Parsed
- Failed
- Reviewed

## Rules

A statement is not the same as its transactions.

Imported statement transactions must retain lineage to the statement/import batch.

## Acceptance Criteria

- statement periods are supported,
- opening/closing balances are explicit,
- source/document lineage is preserved,
- parsing status is represented,
- statement reconciliation state is represented.
