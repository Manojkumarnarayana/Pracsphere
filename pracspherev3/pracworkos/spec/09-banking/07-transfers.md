# Transfers

## Purpose

Transfers tracks movement of money between bank accounts or to external payees.

## Core Fields

- id
- workspace_id
- from_account_id
- to_account_id where internal
- beneficiary_id where external
- amount
- currency
- transfer_date
- scheduled_at where applicable
- transfer_type
- reference
- status
- source_transaction_id
- destination_transaction_id
- notes
- created_at
- updated_at

## Transfer Types

Potential:

- Internal Account Transfer
- Bank Transfer
- UPI
- NEFT
- RTGS
- IMPS
- International
- Other

## Status

- Draft
- Scheduled
- Processing
- Completed
- Failed
- Cancelled

## Execution Boundary

Unless a separately approved bank connector supports transaction initiation, PracWorkOS records/plans transfers rather than sending money.

## Acceptance Criteria

- internal and external transfers are representable,
- source/destination transactions may link,
- transfer status is explicit,
- actual execution is distinguished from tracking/planning.
