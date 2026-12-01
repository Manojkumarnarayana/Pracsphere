# Metrics Registry

## Purpose

Metrics must be defined consistently across PracWorkOS.

## Metric Definition

Potential fields:

- metric_key
- display_name
- owning_domain
- description
- data_type
- unit
- aggregation
- formula
- allowed_dimensions
- date_basis
- currency_behavior
- null_behavior
- version
- sensitivity

## Examples

- open_tasks_count
- overdue_tasks_count
- ticket_resolution_time
- sla_breach_count
- monthly_expense_total
- savings_progress_percent
- bank_charges_total
- active_matters_count
- upcoming_renewals_count
- learning_hours
- trip_budget_variance

## Formula Transparency

Every derived metric should have a documented formula.

## Acceptance Criteria

- metrics have stable keys,
- formulas are documented,
- domain ownership is explicit,
- units/data types are explicit,
- incompatible aggregations are prevented.
