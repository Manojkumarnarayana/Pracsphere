# Data Consistency

## Strong Consistency

Required where business correctness depends on it:

- canonical database mutation
- ownership changes
- payment/financial mapping
- approval decision
- filing status update
- permission update

## Eventual Consistency

Acceptable for:

- search indexing
- reporting projections
- dashboards
- notification fan-out
- derived previews

## User Experience

When data is eventually consistent:

- source record remains authoritative,
- derived views may show data-as-of,
- refresh may be supported.

## Acceptance Criteria

- consistency expectations are documented,
- canonical records are authoritative,
- eventual-consistency lag is observable,
- clients do not treat derived caches as authoritative.
