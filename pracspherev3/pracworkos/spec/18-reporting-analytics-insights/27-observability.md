# Reporting Observability

## Metrics

Potential:

- report runs
- average execution time
- slow report count
- failed reports
- export queue depth
- export failures
- projection lag
- snapshot failures
- insight generation failures
- cache hit ratio

## Tracing

Use correlation IDs for:

- report execution
- export jobs
- scheduled reports
- projection refresh

## Logging

Avoid logging sensitive report rows.

## Acceptance Criteria

- report health is measurable,
- slow/failing queries are identifiable,
- projection lag is observable,
- sensitive row data is not casually logged.
