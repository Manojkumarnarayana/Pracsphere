# Test Coverage Strategy

## Do Not Optimize Only for Percentage

Coverage numbers are secondary to critical-path coverage.

## Critical Areas

Mandatory strong coverage:

- authentication
- authorization
- tenant isolation
- finance precision
- banking import/reconciliation
- legal filing/deadline state
- document access
- automation idempotency
- cross-module links
- migrations

## Coverage Reporting

Coverage may be collected by package/module.

## Acceptance Criteria

- critical risks have explicit tests,
- untested security boundaries block release,
- coverage regressions are visible,
- coverage targets are not used to justify low-value tests.
