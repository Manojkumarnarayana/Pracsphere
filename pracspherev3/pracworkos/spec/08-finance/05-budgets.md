# Budgets

## Purpose

Budgets sets planned spending limits and tracks actual usage.

## Core Fields

- id
- workspace_id
- name
- period_type
- start_date
- end_date
- category_id where applicable
- amount_limit
- currency
- rollover_policy
- alert_thresholds
- status
- created_at
- updated_at

## Period Types

Potential:

- Monthly
- Quarterly
- Yearly
- Custom

## Rollover

Potential:

- none
- positive balance only
- full rollover
- custom

## Budget Usage

Actual spending should be derived from canonical Transactions according to:

- date basis
- categories
- status inclusion
- account/source filters
- currency policy

## Alerts

Examples:

- 50%
- 75%
- 90%
- 100%
- exceeded

## Acceptance Criteria

- category and total budgets are supported,
- spent/remaining are reproducible,
- rollover is explicit,
- alerts are supported,
- transaction scope is documented.
