# Batch 117 — Ratio Library and Metric Evaluation

## Purpose

Batch 117 fixes APP-14 **GAP-PUL-02** by turning stored metric definitions into an evaluated ratio library.

## Account analytics tags

Ledger accounts now support `analysis_tags_json`. Tags are entity-owned classification metadata used by PracPulse analytics without changing journal posting.

Seeded metric definitions use these tags:

- `current_asset`
- `current_liability`
- `inventory`
- `debt`
- `equity`
- `revenue`
- `cogs`
- `trade_receivable`
- `trade_payable`
- `ebit_component`
- `capital_employed`
- `interest_expense`

If a required tag is not configured, the metric returns `configuration_required` and lists the missing tags. It does not silently return zero.

## Expression engine

Metric definitions now store:

- `expression_json`
- `format`
- `period_basis`
- `system_seeded`

Supported expression primitives include:

- period movement
- profit-signed period movement
- closing balance
- average opening/closing balance
- period day count
- constants
- add / subtract / multiply / divide

Legacy numerator/denominator account-type definitions remain evaluable.

## Seeded library

Every legal entity lazily receives nine idempotent system definitions:

1. Current ratio
2. Quick ratio
3. Debt to equity
4. Gross margin %
5. DSO
6. DPO
7. DIO
8. ROCE %
9. Interest cover

## API

- `GET /api/v1/pulse/metrics` ensures and returns the entity's metric library.
- `GET /api/v1/pulse/metrics/{id}/values` evaluates one metric.
- `GET /api/v1/pulse/metric-values` evaluates the full active library for a date range.

## UI

The Metrics screen now shows evaluated values, period basis, seeded/custom status and any missing account classifications.

## Migration

`089_metric_ratio_engine.sql`

Sequence: `088 -> 089`.

## Validation

Focused tests verify:

- the required nine seeded metrics exist;
- tagged current-ratio evaluation;
- missing-tag reporting;
- average-balance/day-count evaluation for DSO.
