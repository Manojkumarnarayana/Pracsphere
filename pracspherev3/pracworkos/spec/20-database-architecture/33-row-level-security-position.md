# Row Level Security Position

Status: Amended 2026-09-26 by SPEC-031 (previous position: "may be adopted later").

## Position

PostgreSQL Row Level Security is adopted for every tenant-scoped table as a defense-in-depth layer beneath application authorization and repository scoping. Application isolation must remain complete without RLS; RLS exists to make a scoping bug fail closed instead of leaking.

## Policy

```sql
ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <table> FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON <table>
  USING (organization_id = current_setting('app.organization_id', true)::uuid)
  WITH CHECK (organization_id = current_setting('app.organization_id', true)::uuid);
```

An empty or missing setting yields zero rows, never all rows.

## Database Roles

- `pracworkos_app` — application role; not table owner; no BYPASSRLS,
- `pracworkos_maintenance` — migrations, backfills, platform jobs; BYPASSRLS; usage audited,
- `pracworkos_readonly` — reporting/replica access; RLS applies.

## Connection Pooling

- `SET LOCAL app.organization_id` and `app.principal_id` are issued inside every tenant-scoped transaction by the session factory, so pooled connections never carry stale context,
- transaction-level pooling (PgBouncer transaction mode) is compatible because settings are transaction-local,
- a test asserts that a fresh transaction without context returns zero rows from a tenant-scoped table.

## Background Jobs And Admin Operations

- workers restore the organization context from the job payload before opening a transaction,
- platform-wide operations (purge, retention, backfills) iterate organizations and run each in its own context, or use the maintenance role with an audited reason.

## Migrations

- RLS is enabled table by table in the migration that adds `organization_id NOT NULL`,
- a migration test asserts a `tenant_isolation` policy exists on every table containing `organization_id`, with an explicit allowlist for platform-global tables,
- `EXPLAIN` tests confirm indexes leading with `organization_id` are used with the policy predicate.

## Debugging

Developers use the application role with an explicit `SET LOCAL app.organization_id` in psql; the maintenance role is never used for routine debugging.

## Acceptance Criteria

- every tenant-scoped table has an enabled and forced `tenant_isolation` policy,
- application isolation is complete without RLS,
- pooled connections cannot leak tenant context,
- maintenance-role usage is audited.
