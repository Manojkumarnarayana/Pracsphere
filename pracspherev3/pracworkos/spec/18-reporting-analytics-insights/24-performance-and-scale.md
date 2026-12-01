# Reporting Performance & Scale

## Requirements

Reporting must support:

- pagination,
- bounded group cardinality,
- asynchronous heavy exports,
- query timeouts,
- cached safe aggregates where appropriate,
- projection tables/materialized views,
- rate limits.

## Heavy Reports

Expensive reports may execute as background jobs.

## Query Safety

Avoid arbitrary unrestricted user SQL.

Custom reporting should use controlled dimensions/metrics/filters.

## Acceptance Criteria

- heavy operations are bounded,
- expensive exports are asynchronous,
- queries are controlled,
- platform can scale reporting independently.
