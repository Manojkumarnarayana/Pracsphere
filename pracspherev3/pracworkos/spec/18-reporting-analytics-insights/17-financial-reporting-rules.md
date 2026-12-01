# Financial Reporting Rules

## Purpose

Financial reporting needs stricter precision and double-counting controls.

## Requirements

- Decimal/NUMERIC monetary values
- explicit ISO currency
- transfer treatment
- Banking-to-Finance mapping
- original currency retention
- FX source/date where converted
- date basis documented

## Canonical Finance Rule

Finance reports should count canonical Finance Transactions, not every contextual link.

Examples:

Travel Expense -> Finance Transaction

Legal Expense -> Finance Transaction

Banking Transaction -> Finance Transaction

These should not create multiple counts.

## Acceptance Criteria

- double counting is prevented,
- transfer rules are explicit,
- currency conversion is traceable,
- Finance remains canonical for financial reporting.
