# Environment Management

## Environments

At minimum:

- local/development
- test/CI
- staging
- production

## Separation

Each environment should have separate:

- database
- Redis
- object storage
- secrets
- external integration credentials where practical

## Production-Like Staging

Staging should resemble production architecture enough to validate deployments and migrations.

## Acceptance Criteria

- production is isolated,
- staging can test release procedures,
- environment identity is explicit,
- production data is not casually copied into lower environments.
