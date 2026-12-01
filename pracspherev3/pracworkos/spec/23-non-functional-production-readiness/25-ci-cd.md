# CI/CD Requirements

## CI Gates

Potential:

Backend:

- formatting/lint
- type checks
- unit tests
- integration tests
- migration tests
- OpenAPI generation
- security scan

Web:

- lint
- type check
- tests
- build

Mobile:

- lint
- type check
- tests/build validation

Shared:

- dependency scan
- secret scan
- contract checks

## CD

Deployment pipeline should:

- identify release,
- use immutable/reproducible artifacts,
- run controlled migration,
- deploy,
- smoke test,
- monitor.

## Acceptance Criteria

- main branch is protected by CI,
- failed gates block release,
- artifacts are traceable to commit,
- production deployment is auditable.
