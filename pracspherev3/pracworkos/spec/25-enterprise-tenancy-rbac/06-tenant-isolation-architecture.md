# Tenant Isolation Architecture

Status: Approved (SPEC-031, approved 2026-09-26)

## Purpose

Defines the isolation controls that guarantee one organization can never read, write, infer or be affected by another organization's data. Extends `spec/22-security-privacy-audit-compliance/08-tenant-isolation.md` and `spec/20-database-architecture/06-tenancy-workspace-scoping.md`.

## Isolation Model

Baseline: **shared database, shared schema, discriminator column** (`organization_id`) with defense in depth.

```text
Layer 1  Authorization service        membership + permission + scope
Layer 2  Repository scoping           every query filtered by organization_id (and workspace_id)
Layer 3  Schema constraints           composite FKs / uniqueness include organization_id
Layer 4  PostgreSQL Row Level Security policies keyed by app.organization_id
Layer 5  Subsystem scoping            storage, search, cache, queue, notifications, exports, logs
Layer 6  Tests and monitoring         cross-tenant test suite, isolation-denial alerts
```

No single layer is trusted alone.

## Layer 2 – Repository Scoping

- A `TenantScopedRepository` base class supplies `organization_id` (and `workspace_id` where applicable) from the request context to every `select`, `update` and `delete`.
- Raw queries bypassing the base class are prohibited for tenant-scoped tables; a lint/CI check flags `select(Model)` without `.where(Model.organization_id == ...)` in tenant-scoped modules.
- Bulk operations validate that every target id belongs to the context organization before mutation and reject the whole batch otherwise.

## Layer 3 – Schema Constraints

See `19-tenancy-rbac-database-requirements.md`:

- `organization_id UUID NOT NULL` on every tenant-scoped table,
- `workspace_id` tables carry a composite FK `(workspace_id, organization_id) REFERENCES workspaces(id, organization_id)`, so a row can never point at a workspace of another organization,
- child→parent references in the same organization use composite FKs `(parent_id, organization_id)` where practical,
- unique constraints that are business-unique per tenant include `organization_id`,
- generic relationship rows carry `organization_id` and require both endpoints to share it.

## Layer 4 – Row Level Security

Row Level Security is adopted for all tenant-scoped tables (supersedes the "later if justified" position in `spec/20-database-architecture/33-row-level-security-position.md`).

Policy template:

```sql
ALTER TABLE office_projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE office_projects FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON office_projects
  USING (organization_id = current_setting('app.organization_id', true)::uuid)
  WITH CHECK (organization_id = current_setting('app.organization_id', true)::uuid);
```

Rules:

- the application database role does not own the tables and cannot bypass RLS,
- a separate `pracworkos_maintenance` role with `BYPASSRLS` is used only by migrations, backfills and platform jobs, and its use is audited,
- the setting is applied with `SET LOCAL` inside each transaction so pooled connections never leak context (`05-tenant-context-resolution.md`),
- an empty/missing setting yields zero rows, never all rows,
- RLS is enabled table by table through migrations with a test asserting the policy exists for every tenant-scoped table (`spec/20-database-architecture/38-database-testing.md`).

## Layer 5 – Subsystem Scoping

### Object Storage

- object keys are prefixed `org/{organization_id}/ws/{workspace_id}/...`,
- presigned URLs are minted only after authorization and carry the shortest practical expiry,
- listing operations are never exposed to clients; the database is the index,
- per-organization storage quota and usage accounting (`16-tenant-configuration-entitlements-and-quotas.md`).

### Search

- every search document stores `organization_id`, `workspace_id`, `record_type`, `classification` and an access vector,
- every query is filtered by `organization_id` before any ranking,
- suggestions, recent items and saved searches are per organization,
- index rebuilds run per organization.

### Cache

- Redis keys are namespaced `org:{organization_id}:...`; platform keys use `platform:`,
- capability/permission caches are keyed by (organization_id, principal_id, membership version) and invalidated on any role/membership change,
- rate-limit buckets exist per organization and per principal.

### Queues, Events, Outbox

- payloads carry `organization_id`; consumers restore context; cross-tenant fan-out is impossible by construction,
- dead-letter handling is per organization so one tenant's poison messages cannot block others,
- per-organization concurrency limits prevent noisy-neighbour starvation.

### Notifications, Reminders, Automation

- notification templates, channels and delivery logs are organization-scoped,
- automation rules run only against records of their own organization; actions cannot target other organizations,
- webhooks are registered per organization and signed with organization-specific secrets.

### Reports, Exports, Insights

- report definitions, snapshots and exports carry `organization_id`,
- exports are written to the organization's storage prefix and are downloadable only by authorized members,
- platform-level analytics use aggregated, non-identifying metrics only.

### Logs, Traces, Metrics

- structured logs and spans include `organization_id`; organization administrators see only their own audit/activity, never raw platform logs,
- metrics are tagged by organization for capacity and noisy-neighbour detection; tag cardinality is managed by hashing/bucketing where needed.

### Backups And Restore

- platform backups cover all organizations; per-organization logical export/restore is supported for offboarding, migration and legal requests (`15-tenant-lifecycle.md`),
- restore drills include a cross-tenant verification step.

## Layer 6 – Testing And Monitoring

Mandatory automated tests (extends `docs/developer/22-authorization-testing-guide.md`):

1. same permission, different organization → 403/404,
2. guessed foreign `record_id` in every collection and detail endpoint → 403/404,
3. body `organization_id`/`workspace_id` spoofing → 422,
4. cross-organization relationship creation → rejected,
5. search/suggestion/report/notification leakage → none,
6. worker executing a job for organization A cannot touch organization B rows (RLS assertion),
7. RLS policy presence for every tenant-scoped table.

Monitoring (`spec/22-security-privacy-audit-compliance/36-security-monitoring.md`): isolation denials, RLS empty-context queries, maintenance-role usage and cross-organization switch anomalies raise security events.

## Dedicated Deployments

Enterprise tiers may be deployed with a dedicated database or dedicated stack. The isolation model above still applies unchanged inside that deployment. Routing requests to per-organization databases is a future infrastructure feature and must not require code forks.

## Acceptance Criteria

- six isolation layers are defined,
- RLS is normative with a policy template, roles and pooling rules,
- storage, search, cache, queue, notification, report, log and backup scoping are specified,
- the cross-tenant test list is normative,
- dedicated deployment is compatible with the pool model.
