# Seed & Reference Data

## Seed Data

Examples:

- default roles,
- default categories,
- standard settings,
- platform registry entries,
- event/relationship type registries.

## Rules

Seed operations should be idempotent.

Environment-specific demo data must be separate from production reference data.

## Acceptance Criteria

- reference seeds are repeatable,
- production seed is minimal,
- demo/test data is separated,
- stable keys are used rather than fragile numeric IDs.
