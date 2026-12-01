# Data Model Consistency Gate

## Required Conventions

- opaque UUID primary keys,
- human references separate from primary keys,
- UTC/timezone-aware instant storage,
- date-only values remain dates,
- Decimal/NUMERIC money,
- ISO currency codes,
- domain-owned status models,
- explicit workspace/tenant scope,
- archive/soft-delete rules,
- optimistic concurrency where required,
- relational constraints for critical invariants.

## Gate

Pass when new module models follow the common data model and deliberate exceptions are documented.

## Checks

- no float-based money,
- no one-global-status enum,
- no client-generated trusted tenant scope,
- no duplicate canonical entities,
- no unclear time semantics,
- no destructive history rewrite without explicit lifecycle rule.

## Acceptance Criteria

- common data conventions are consistent,
- exceptions are documented,
- financial/date/identity semantics are unambiguous,
- history-critical records preserve lineage.
