# Release Evidence Pack

## Purpose

A production release should have objective evidence.

## Suggested Evidence

### Build

- backend build/test result
- web build result
- mobile build validation
- dependency lock state

### Contract

- OpenAPI artifact/diff
- generated client build

### Database

- migration revision
- migration test
- backup confirmation

### Security

- authz/tenant tests
- dependency scan
- secret scan
- security review

### Quality

- automated test summary
- critical E2E result
- performance baseline

### Operations

- deployment record
- smoke test
- health status
- alert/monitoring state
- rollback target

## Acceptance Criteria

- evidence is release-specific,
- evidence is reproducible or reviewable,
- failed gates are not hidden.
