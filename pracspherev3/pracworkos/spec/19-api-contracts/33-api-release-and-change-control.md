# API Release & Change Control

## Review Requirements

API changes should identify:

- endpoint/schema affected,
- compatibility impact,
- client impact,
- migration required,
- OpenAPI diff.

## Breaking Change Gate

Breaking changes require explicit approval and version/migration plan.

## Generated Clients

After API contract change:

1. regenerate OpenAPI,
2. regenerate client,
3. compile web,
4. compile mobile,
5. run contract tests.

## Acceptance Criteria

- API changes are reviewable,
- OpenAPI diff is part of release process,
- client generation is repeatable,
- breaking changes cannot slip in silently.
