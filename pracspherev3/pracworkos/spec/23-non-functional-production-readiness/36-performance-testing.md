# Performance Testing

## Test Types

Potential:

- endpoint load
- concurrency
- DB-heavy list queries
- search
- file upload/download
- report generation
- event/worker throughput
- import processing

## Scenarios

Use realistic:

- data volumes,
- filters,
- concurrent users,
- payload sizes.

## Acceptance Criteria

- critical endpoints have load baselines,
- obvious N+1/query regressions are caught,
- worker throughput is measurable,
- performance results are retained for comparison.
