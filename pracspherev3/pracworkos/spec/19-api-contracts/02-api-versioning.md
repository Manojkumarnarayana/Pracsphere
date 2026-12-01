# API Versioning

## Strategy

PracWorkOS should begin with a stable API prefix:

```text
/api/v1
```

## Breaking Change

Examples:

- removing a field,
- changing field meaning,
- changing type,
- changing required/optional semantics,
- renaming route/resource,
- changing pagination shape,
- changing status semantics incompatibly.

## Non-Breaking Change

Examples:

- adding optional response field,
- adding endpoint,
- adding enum value only where clients tolerate unknown values,
- adding optional filter.

## Deprecation

Deprecated APIs should document:

- replacement,
- migration guidance,
- deprecation date,
- planned removal version.

## Rule

Do not create a new API version for every feature.

Version only when compatibility cannot reasonably be maintained.

## Acceptance Criteria

- v1 prefix is defined,
- breaking-change rules are documented,
- deprecation process exists,
- compatibility tests are required.
