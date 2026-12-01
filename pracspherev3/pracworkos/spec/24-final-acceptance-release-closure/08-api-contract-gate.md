# API Contract Gate

## Required

Before implementation release:

- `/api/v1` strategy is respected,
- OpenAPI generates successfully,
- operation IDs are unique,
- request/response schemas are explicit,
- Problem Details errors are consistent,
- pagination is bounded,
- optimistic concurrency is handled,
- idempotency exists where needed,
- file API follows upload-intent/finalize flow,
- web/mobile generated clients compile.

## Breaking Changes

Breaking API changes require explicit version/migration handling.

## Gate Evidence

Potential:

- OpenAPI artifact,
- OpenAPI diff,
- generated TypeScript client build,
- endpoint tests,
- authorization tests.

## Acceptance Criteria

- OpenAPI is reproducible,
- web/mobile share contract types,
- accidental contract drift is caught in CI.
