# Enterprise Tenancy & RBAC Overview

Status: Approved (SPEC-031, approved 2026-09-26)

## Purpose

This specification area makes PracWorkOS an enterprise-grade, multi-tenant platform with a fully defined role-based access control (RBAC) model.

It closes the multi-tenancy questions left open in `spec/00-foundation/12-open-questions.md` and turns the "potential" organization/tenant scopes referenced across SPEC-003, SPEC-004, SPEC-025, SPEC-026 and SPEC-028 into normative requirements.

## Why This Area Exists

The 2026-09-26 audit of `spec/` and `docs/` found that:

- no specification defined an Organization (tenant) entity, its lifecycle or its relationship to workspaces,
- the identity/access specifications listed organization/tenant scopes only as "potential",
- the authorization precedence model was deferred "until before implementation" although implementation (PW-003/PW-004) already exists,
- permission keys in domain specifications (`project.read`) and in the backend (`office.project.read`) used different shapes,
- no canonical role catalog existed,
- enterprise identity (SSO, SCIM, organization security policy), tenant lifecycle, entitlements and per-tenant isolation controls were unspecified.

## Scope

This area defines:

1. the tenancy model decision (Organization = tenant),
2. the Organization entity and organization membership,
3. tenant context resolution for API, workers and background jobs,
4. tenant isolation architecture across database, storage, search, cache, queues, logs and exports,
5. the formal RBAC model: principals, permissions, roles, scopes, assignments,
6. the permission registry and naming rules,
7. the system role catalog,
8. the deterministic authorization policy and precedence,
9. scope conditions and record-level (attribute-based) policies,
10. delegated administration and separation of duties,
11. enterprise identity: SSO, verified domains, SCIM, service accounts,
12. organization security policies, support access and break-glass,
13. tenant lifecycle,
14. tenant configuration, entitlements and quotas,
15. tenant observability, audit and compliance,
16. API and database requirements,
17. the migration path from the current workspace-only implementation,
18. acceptance criteria.

## Relationship To Other Specifications

| Area | Relationship |
|---|---|
| SPEC-001 Foundation | Terminology and workspace model are amended to place workspaces inside organizations. |
| SPEC-003 Data Model | `organization_id` becomes mandatory on tenant-scoped records. |
| SPEC-004 Identity & Access | Role, permission, scope, membership and decision-flow specs are amended; this area is the detailed definition. |
| SPEC-025 API Contracts | Request context and tenant context are made normative. |
| SPEC-026 Database | Tenancy scoping and RLS position are made normative. |
| SPEC-028 Security | Tenant isolation, privileged access and access review are extended. |
| SPEC-030 Release Gates | The Identity & Access gate gains organization-level checks. |

Where an older specification conflicts with this area, this area takes precedence as the approved current specification (see `spec/00-foundation/10-specification-governance.md`).

## Non-Goals

This area does not define:

- billing/subscription vendor integration (only the entitlement model the billing layer must feed),
- a specific identity provider product,
- a dedicated-database-per-tenant runtime (allowed as a future deployment option; the pool model is the baseline).

## Acceptance

SPEC-031 is complete when every file listed in `spec/batches/SPEC-031-enterprise-tenancy-rbac.md` exists and the acceptance criteria in `21-enterprise-tenancy-rbac-acceptance-criteria.md` are satisfied.
