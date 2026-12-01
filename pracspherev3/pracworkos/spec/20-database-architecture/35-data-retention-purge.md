# Data Retention & Purge

## Retention Classes

Potential:

- canonical business records,
- audit history,
- activity history,
- events,
- notifications,
- automation runs,
- temporary exports,
- imports/staging.

## Purge Rules

Purge jobs must:

- be scoped,
- be auditable,
- respect legal/compliance retention,
- avoid orphaning canonical relationships unexpectedly.

## User Deletion

Privacy-driven deletion requires domain-specific handling and should not be implemented as blind cascading deletion.

## Acceptance Criteria

- retention is explicit,
- purge is controlled,
- canonical integrity is protected,
- legal/privacy requirements can override defaults.
