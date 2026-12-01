# Relationship Service Developer Guide

## Responsibilities

The Relationship Service should:

- validate source/target,
- validate relationship type,
- authorize both sides,
- enforce cardinality,
- prevent duplicates,
- persist relationship,
- emit audit/event,
- resolve safe summaries.

## Do Not

- mutate source-domain records directly,
- infer access from relationship existence,
- embed unrestricted source snapshots into relationship metadata.

## Suggested Backend Module

```text
backend/app/modules/relationships/
├── models.py
├── schemas.py
├── repository.py
├── service.py
├── router.py
├── registry.py
├── validators.py
├── permissions.py
├── events.py
└── tests/
```
