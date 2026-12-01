# Tenant & Workspace Isolation

## Principle

The tenant is the Organization (`spec/25-enterprise-tenancy-rbac/02-tenancy-model-decision.md`). A principal must never access another organization's data by changing an identifier, header, body field, search query, report filter, notification, relationship or export.

## Controls

Six mandatory layers (`spec/25-enterprise-tenancy-rbac/06-tenant-isolation-architecture.md`):

1. authorization service — organization membership, workspace membership, permission, scope condition,
2. repository scoping — every query filtered by `organization_id` from the request context,
3. schema constraints — `organization_id NOT NULL`, composite FKs to workspaces, tenant-scoped uniqueness,
4. PostgreSQL Row Level Security on every tenant-scoped table, transaction-local session variables,
5. subsystem scoping — storage key prefixes, search document filters, cache namespaces, queue payload context, per-organization notifications, reports, exports, logs,
6. tests and monitoring — cross-tenant test suite in CI, isolation-denial alerts.

## Background Workers

Workers must preserve tenant/workspace context when processing jobs/events.

## Search / Reports

Search projections and reporting aggregates must retain scope metadata.

## Platform Access To Tenant Data

Platform operators reach customer data only through governed support access, impersonation with consent, or break-glass — each time-boxed, scoped and visible in the customer's audit log (`spec/25-enterprise-tenancy-rbac/14-organization-security-policies.md`).

## Acceptance Criteria

- API isolation is enforced,
- background work preserves scope,
- search/reporting/notifications/exports cannot leak other tenants,
- automated tests cover cross-tenant ID swapping, body/header spoofing and worker context,
- RLS policies exist on every tenant-scoped table,
- platform access to tenant data is governed and audited.
