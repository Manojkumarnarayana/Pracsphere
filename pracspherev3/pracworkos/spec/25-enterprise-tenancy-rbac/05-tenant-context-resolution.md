# Tenant Context Resolution

Status: Approved (SPEC-031, approved 2026-09-26)

## Purpose

Defines how the backend establishes the organization and workspace context for every unit of work, so that isolation never depends on unverified client input.

## Request Context Fields

Extends `spec/19-api-contracts/17-request-context.md`. The request context must carry:

| Field | Source | Required |
|---|---|---|
| request_id, correlation_id | middleware | yes |
| principal (type, id) | authentication | yes for protected routes |
| session_id | authentication | yes for users |
| organization_id | resolved (below) | yes for tenant-scoped routes |
| workspace_id | route | yes for workspace routes |
| membership_ids | resolved | yes when organization/workspace present |
| effective_roles / capability snapshot | resolved lazily | optional |
| locale, timezone | user/org settings | optional |
| client_type, client_version | headers | optional |

The context is stored in a request-scoped `ContextVar` and is available to services, repositories, event publishers and audit writers without being passed manually.

## Resolution Order

For an HTTP request the organization context is resolved in this order; the first authoritative source wins and later sources are only validated against it:

1. **Route path** – `/organizations/{organization_id}/...` sets the organization; `/workspaces/{workspace_id}/...` sets the workspace and derives the organization from `workspaces.organization_id`.
2. **Record path** – `/records/{record_type}/{record_id}` derives workspace and organization from the record after existence check under the principal's accessible organizations.
3. **Session active organization** – for organization-less routes such as `/me/inbox`, the session's active organization is used.
4. **`X-Organization-ID` header** – accepted only as a *hint* for step 3; if present it must equal the resolved organization or the request fails with 400 `ORGANIZATION_CONTEXT_MISMATCH`.

Client-supplied body fields never set tenant context. A body containing `organization_id` or `workspace_id` that differs from the resolved context is rejected with 422.

## Validation Steps

After resolution the backend must verify, in order:

1. organization exists and status permits the operation (ACTIVE; READ_ONLY allows safe methods and exports),
2. principal has an ACTIVE organization membership (or platform role with support access, `14-organization-security-policies.md`),
3. workspace, when present, belongs to the organization and is not archived for write operations,
4. principal has an ACTIVE workspace membership or an explicit share/guest grant,
5. permission and scope checks (`10-authorization-policy-and-precedence.md`).

Failure at steps 1–3 returns 404 for sensitive workspaces where existence must not leak, otherwise 403 (`spec/19-api-contracts/16-authorization.md`).

## Global Aggregation Surfaces

Home, My Work, Inbox, Calendar, Today, Starred, Notifications and global search aggregate only within the session's active organization. Cross-organization aggregation is not supported in v1; the client must switch organization.

## Database Session Binding

Before the first query of a tenant-scoped unit of work the repository layer must execute:

```sql
SET LOCAL app.organization_id = '<uuid>';
SET LOCAL app.principal_id = '<uuid>';
```

inside the transaction. RLS policies (`06-tenant-isolation-architecture.md`) read these settings. Platform-level maintenance jobs set `app.organization_id = ''` and use a dedicated role that bypasses RLS explicitly and is audited.

## Background Jobs, Events And Scheduler

- every job/event payload carries `organization_id`, optional `workspace_id`, `actor` and `correlation_id`,
- a worker must restore the tenant context from the payload before calling domain services and must fail the job if the organization is not ACTIVE/READ_ONLY (jobs for SUSPENDED organizations are parked, not dropped),
- scheduled fan-out (recurring, SLA timers, reminders) iterates organizations and executes each organization's work in its own context and transaction,
- outbox rows carry `organization_id` so consumers cannot mix tenants.

## Service Identities And API Keys

A service identity is bound to exactly one organization (or the platform). Its API key resolves the organization directly; a route for another organization fails at step 2.

## Logging

Every structured log line and trace span emitted during a request or job includes `organization_id` and `workspace_id` when known. Organization administrators can only be shown logs/audit filtered to their organization.

## Acceptance Criteria

- resolution order and precedence are normative,
- client body/header input cannot set tenant context,
- workers and scheduler preserve context,
- database session variables are set for every tenant-scoped transaction,
- context mismatch error codes are defined.
