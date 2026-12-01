# Migrations & Alembic

## Tool

Use Alembic for PostgreSQL schema migrations.

## Migration Rules

Every migration should:

- be reviewable,
- have a stable revision,
- declare dependency/down revision,
- avoid environment-specific assumptions,
- consider production data volume,
- document destructive operations.

## Autogenerate

Alembic autogenerate may assist but must be reviewed.

## Upgrade

Forward migration is the normal production path.

## Downgrade

Downgrade may be provided where safe, but production rollback should not assume every data migration is reversible.

## Acceptance Criteria

- migrations are version-controlled,
- autogenerate output is reviewed,
- destructive changes are explicit,
- migration order is deterministic.
