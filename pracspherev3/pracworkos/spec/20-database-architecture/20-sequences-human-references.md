# Sequences & Human References

## Purpose

Some domains need readable references.

Examples:

```text
TKT-2026-000123
MAT-2026-0014
JOB-0000982
```

## Requirements

- reference generation is server-side,
- uniqueness scope is explicit,
- concurrency-safe allocation is required,
- gaps are acceptable unless legal/business requirements say otherwise.

## Rule

Human references are not primary keys.

## Acceptance Criteria

- generators are concurrency-safe,
- format is configurable where required,
- uniqueness is DB-protected,
- references remain immutable unless explicit migration exists.
