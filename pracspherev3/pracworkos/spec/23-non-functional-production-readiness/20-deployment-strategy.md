# Deployment Strategy

## Goals

Deployment should be:

- repeatable,
- automated,
- observable,
- reversible where possible,
- environment-specific.

## Deployment Order

Potential:

1. validate build/tests,
2. run compatible DB migration,
3. deploy backend/workers,
4. deploy web,
5. publish mobile separately,
6. run smoke tests,
7. monitor.

## Low-Downtime

Prefer rolling/replacement deployment for stateless services.

## Acceptance Criteria

- deployment steps are scripted,
- migrations are controlled,
- smoke tests run,
- release identity is visible.
