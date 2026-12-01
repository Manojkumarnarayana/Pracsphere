# Migration & Release Gate

## Release Identity

Every release should have:

- release ID
- semantic/application version
- commit SHA
- build time
- Alembic revision
- OpenAPI contract version/diff
- release notes.

## Migration Gate

Confirm:

- migration tested from previous production revision,
- destructive changes reviewed,
- backfills are safe/resumable,
- app rollback compatibility considered.

## Deployment Gate

Confirm:

- CI green,
- configuration valid,
- secrets available,
- backup/recovery point current,
- smoke tests ready,
- monitoring active.

## Acceptance Criteria

- release is reproducible,
- migration state is known,
- rollback/containment path exists,
- post-deployment verification is defined.
