# Test & Quality Gate

## Required Test Families

- unit
- service/domain
- repository/PostgreSQL integration
- API
- authorization
- tenant isolation
- web component/integration
- mobile validation
- end-to-end critical paths
- migration
- security
- performance
- data-volume

## Critical Coverage

Strong evidence required for:

- auth/authz,
- tenant isolation,
- finance precision,
- bank reconciliation/import,
- legal deadlines/filing state,
- document access,
- automation idempotency,
- cross-module linking.

## Acceptance Criteria

- CI blocks on critical failures,
- security boundary tests exist,
- PostgreSQL-dependent behavior runs on PostgreSQL,
- critical workflows have end-to-end coverage.
