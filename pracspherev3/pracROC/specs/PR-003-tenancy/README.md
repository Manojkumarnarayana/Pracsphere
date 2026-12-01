# PR-003-tenancy — README.md

## Overview

PR-003 makes PracROC a multi-tenant platform. A tenant ("organisation" in the UI) is a professional-services firm or a corporate secretarial team. Every business record created by later batches belongs to a tenant, and every tenant-scoped API request must name the tenant it acts on in the `X-Tenant-ID` header.

The batch delivers two tables (`tenants`, `tenant_memberships`), a tenant directory API (`/api/v1/tenants`), the request dependency `get_tenant_context` that every later router uses to resolve and verify the active tenant, and the frontend plumbing that stores the active organisation and attaches the header to every API call.

The backend core is built. The frontend plumbing and the Select Organisation screen (`#organisations`, with Create Organisation) are built. Tenant administration (deactivate, add or remove members) is not part of the code written by this batch; a tenant can be renamed only through the later settings API, and the Organisation Settings screen is still a placeholder.

---

## Specification ID

`PR-003` — Multi-Tenancy (folder `specs/PR-003-tenancy`, requirement code `TNT`).

---

## Status

Static review of the working tree on 2026-10-03. Nothing was executed.

| Area | Status | Evidence |
|---|---|---|
| `tenants` and `tenant_memberships` models | Built | `backend/app/models/tenant.py`, `backend/app/models/tenant_membership.py` |
| Migration | Built | `backend/migrations/versions/0003_multitenancy.py` |
| Schemas | Built | `backend/app/schemas/tenant.py` |
| Repository helpers | Built | `backend/app/repositories/tenants.py` |
| Tenant resolution dependency | Built | `backend/app/core/tenancy.py` |
| Tenant directory API (list, create, read, members) | Built | `backend/app/api/v1/tenants.py` |
| Active tenant echo API | Built | `backend/app/api/v1/tenant_context.py` |
| Tenant rename | Partial | not in this module; `PUT /api/v1/settings/organisation` (`backend/app/api/v1/settings.py`) renames the tenant for `owner` / `admin` / superuser and records a `TENANT_SETTINGS_UPDATED` security audit event |
| Tenant deactivate, reactivate, delete API | Planned | no route exists |
| Membership add / remove in this module | Planned | membership edits live in `backend/app/api/v1/access.py` (PR-004); invitation acceptance is not implemented |
| Audit record for tenant creation | Planned | no audit write in `create_tenant` |
| First-tenant CLI | Built | `backend/scripts/create_tenant.py` |
| Frontend tenant store and `X-Tenant-ID` header | Built | `frontend/src/store/tenantStore.ts`, `frontend/src/api/client.ts` |
| Tenant bootstrap after login | Built | `frontend/src/features/auth/AuthBootstrap.tsx` |
| Organisation switcher in the sidebar | Built | `frontend/src/components/navigation/Sidebar.tsx` (`OrganisationSwitcher`) |
| Tenant-keyed query hook | Partial | `frontend/src/hooks/useTenantQuery.ts` — used by `Topbar.tsx`, `DashboardPage.tsx` and many module pages; other pages still fetch in `useEffect` (e.g. `frontend/src/pages/billing/BillingDashboardPage.tsx`) |
| Select Organisation screen (`#organisations`) | Built | `frontend/src/pages/shell/SelectOrganisationPage.tsx` — wired to `listTenantDirectory()` |
| Create Organisation UI | Built | modal form in `SelectOrganisationPage.tsx` calling `createTenant()` |
| No-organisation empty state | Partial | Select Organisation shows "You are not a member of any organisation yet"; the sidebar shows "No organisation"; no guard on other pages |
| Model-level unit tests | Built | `backend/tests/test_tenancy_unit.py` |
| Directory listing tests (handler called directly) | Built | `backend/tests/test_shell_tenants_directory.py` |
| HTTP-level cross-tenant denial tests | Planned | no test calls `get_tenant_context`, `GET /tenants/{tenant_id}` or `/members` with two tenants |

---

## Scope

- Tenant model and tenant membership model.
- User-to-tenant relationship (a user may belong to several tenants; one membership per user per tenant).
- Active tenant resolution from the `X-Tenant-ID` header with server-side membership verification.
- Tenant creation (creator becomes `owner`), listing of the caller's tenants, tenant read, member listing.
- Tenant-aware dependency reused by every later module router.
- Frontend tenant store, persistence of the active tenant, header injection, organisation switcher.
- Migration `0003_multitenancy`.
- Isolation tests.

---

## Out of Scope

- Roles, permissions, teams, invitations and member administration — [PR-004-users-access](../PR-004-users-access/README.md).
- Enterprise RBAC (`rbac_*` tables, `require_permission_code`) — [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md).
- Central audit log and security events — [PR-048-audit-security](../PR-048-audit-security/README.md).
- Organisation profile fields shown on the Organisation Settings mock (legal name, PAN, GSTIN, address, logo, timezone, default financial year). The `tenants` table has no such columns; the settings module stores them in `tenant_settings` (migration `0052_settings_tenant_settings`).
- Database-level row security (PostgreSQL RLS), per-tenant schemas or per-tenant databases. Isolation is enforced in application queries only.
- Billing plans, tenant quotas and tenant-level feature flags.

---

## Dependencies

Upstream (this batch builds on):

- [PR-001-foundation](../PR-001-foundation/README.md) — FastAPI app, router registry, error body, request ID, SQLAlchemy base, Alembic.
- [PR-002-authentication](../PR-002-authentication/README.md) — `users` table, Bearer access token, `get_current_user`.

Downstream (these rely on this batch):

- [PR-004-users-access](../PR-004-users-access/README.md) — adds `tenant_memberships.role_id` and edits memberships.
- [PR-005-client-management](../PR-005-client-management/README.md) and every later feature batch through PR-051 — each tenant-owned table carries `tenant_id`, and each router depends on `get_tenant_context`.
- [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md) — permission evaluation scoped by `TenantContext.membership`.
- [PR-056-security-auth-hardening](../PR-056-security-auth-hardening/README.md) — audits tenant-context usage across routers.

---

## As-Built Implementation Map

| Layer | Path | Notes |
|---|---|---|
| Model | `backend/app/models/tenant.py` | `Tenant` → table `tenants` |
| Model | `backend/app/models/tenant_membership.py` | `TenantMembership` → table `tenant_memberships` (`role_id` added by PR-004) |
| Model | `backend/app/models/user.py` | `User.tenant_memberships` relationship |
| Migration | `backend/migrations/versions/0003_multitenancy.py` | revision `0003_multitenancy`, revises `0002_authentication` |
| Schemas | `backend/app/schemas/tenant.py` | `TenantCreate`, `TenantRead`, `TenantDirectoryRead`, `TenantMemberRead` |
| Repository | `backend/app/repositories/tenants.py` | `get_tenant`, `get_membership`, `list_user_tenants` |
| Dependency | `backend/app/core/tenancy.py` | `TenantContext`, `get_tenant_context` |
| Router | `backend/app/api/v1/tenants.py` | prefix `/tenants`, four routes |
| Router | `backend/app/api/v1/tenant_context.py` | prefix `/tenant-context`, one route |
| Registration | `backend/app/api/router.py` | both routers included under `settings.api_prefix` (`/api/v1`) |
| CLI | `backend/scripts/create_tenant.py` | creates a tenant and an `owner` membership for an existing user |
| Frontend store | `frontend/src/store/tenantStore.ts` | Zustand store persisted under `pracroc-tenant` |
| Frontend API | `frontend/src/api/tenants.ts` | `listTenants`, `listTenantDirectory`, `createTenant`, `getTenantContext` |
| Frontend client | `frontend/src/api/client.ts` | request interceptor sets `X-Tenant-ID` |
| Frontend bootstrap | `frontend/src/features/auth/AuthBootstrap.tsx` | loads tenants, selects the first one when none is active |
| Frontend hook | `frontend/src/hooks/useTenantQuery.ts` | TanStack Query keyed by tenant id |
| Frontend switcher | `frontend/src/components/navigation/Sidebar.tsx` | `OrganisationSwitcher` dropdown |
| Frontend component | `frontend/src/components/tenant/TenantSelector.tsx` | antd `Select`; not imported by any file |
| Frontend page | `frontend/src/pages/shell/SelectOrganisationPage.tsx` | wired directory screen with search, filters, cards and Create Organisation; route `#organisations` |
| Tests | `backend/tests/test_tenancy_unit.py` | two model-construction tests |
| Tests | `backend/tests/test_shell_tenants_directory.py` | four tests calling `list_tenants` directly (helpers in `backend/tests/shell_testing.py`) |
| Related tests | `backend/tests/test_security_hardening.py`, `backend/tests/test_audit_rules.py` | tenant-context and exemption checks added by hardening batches |
| Generator | `scripts/PR003.ps1` | original batch output; the working tree has since diverged |

---

## Known Gaps

1. The Select Organisation screen (`#organisations`) is wired, but it shows "Member Since" instead of the mock's "last accessed" time and has no workspace type or "Recent" status: the API stores neither a last-access timestamp nor a workspace type. A create failure other than `409` is reported only as a generic message (no per-field `422` mapping).
2. There is no API to deactivate, reactivate or delete a tenant, and no API in this module to rename a tenant or to add or remove a member (renaming exists only through `PUT /api/v1/settings/organisation`). Deactivation is possible only by editing `tenants.is_active` in the database.
3. `create_tenant` maps `IntegrityError` to `409` only around `db.commit()`. The tenant row is inserted by `db.flush()` before that `try` block, so by static reading a duplicate slug raises outside the handler and would surface as the generic `500` body rather than `409`. Not executed in this review.
4. Any authenticated user may create any number of tenants. There is no platform-level permission, approval or quota (the PR-054 report lists this route as "no obvious authorization marker").
5. Tenant creation and membership creation write no audit record. The platform rule "audit sensitive changes" is not met for this module.
6. A superuser bypasses the membership check on every tenant-scoped route. The original rule ("only through explicit administrative flows") is not enforced, and the bypass is not logged.
7. `GET /api/v1/tenants/{tenant_id}` returns an inactive tenant to its members and answers `404` before `403`, so the two outcomes reveal whether a tenant id exists. `GET /api/v1/tenants/{tenant_id}/members` returns inactive memberships and has no pagination.
8. The frontend never calls `clearTenantState()`. Sign-out clears tokens and the query cache but leaves `pracroc-tenant` in `localStorage`, so the next user on the same browser starts with the previous user's active organisation until the API rejects it. The persisted active tenant is also not checked against the freshly loaded tenant list.
9. Pages that load data once in a `useEffect` with an empty dependency list (for example `frontend/src/pages/billing/BillingDashboardPage.tsx`) do not re-load when the active organisation changes. Pages built on `useTenantQuery` (for example `frontend/src/pages/clients/ClientsPage.tsx`) re-key on the tenant id.
10. No test exercises `get_tenant_context` denial paths (400 / 403 / 404), `GET /tenants/{tenant_id}` or `/members` through the HTTP layer. `backend/tests/test_shell_tenants_directory.py` proves only that the directory listing excludes a non-member tenant, by calling the handler function directly.
11. `tenant_memberships.role` is free text (`String(50)`) with no check constraint. The values the code recognises are `owner`, `admin` and `member`; `superuser` is a synthetic context value that is never stored.
12. The model declares `slug` with `unique=True, index=True`, while the migration creates a separate unique constraint `uq_tenants_slug` plus a non-unique index `ix_tenants_slug`. Model metadata and migration therefore describe different objects.

---

## Mock Screens

| Screen | Image | Prompt | As built |
|---|---|---|---|
| Select Organisation | [`1.9 select-organisation.png`](../mockscreens/01-global-shell/1.9%20select-organisation.png) | [`select-organisation.md`](../mockscreens/prompts/01-global-shell/select-organisation.md) | Wired (`SelectOrganisationPage.tsx`); no last-accessed / workspace-type data |
| Organisation Settings | [`24.3 organisation-settings.png`](../mockscreens/24-settings/24.3%20organisation-settings.png) | [`organisation-settings.md`](../mockscreens/prompts/24-settings/organisation-settings.md) | `PendingScreen` placeholder (`#settings/organisation`); the backing API `GET`/`PUT /api/v1/settings/organisation` exists in the settings module (profile in `tenant_settings`) |
| Main dashboard (organisation switcher in the sidebar) | [`1.5 main-dashboard.png`](../mockscreens/01-global-shell/1.5%20main-dashboard.png) | [`main-dashboard.md`](../mockscreens/prompts/01-global-shell/main-dashboard.md) | Switcher built in `Sidebar.tsx` |

---

## Document Index

| File | Content |
|---|---|
| [README.md](README.md) | This overview, status, implementation map and gaps |
| [SPEC.md](SPEC.md) | Specification: domain model, rules, architecture, platform-rule compliance |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-TNT-*` requirements with status and evidence |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria and sign-off table |
| [API.md](API.md) | The five routes as built, error behaviour, planned endpoints |
| [DATABASE.md](DATABASE.md) | `tenants` and `tenant_memberships` columns, keys, indexes, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Store, header injection, bootstrap, switcher, Select Organisation screen, settings placeholder |
| [BACKEND.md](BACKEND.md) | Module layout, every function, rules enforced, planned items |
| [SECURITY.md](SECURITY.md) | Isolation model, authorization matrix, threats, security gaps |
| [TESTING.md](TESTING.md) | Test inventory as built and the tests required for acceptance |
| [MIGRATION.md](MIGRATION.md) | Revision `0003_multitenancy`: objects created, downgrade, safety notes |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist with statically verified items ticked |

---

## Related Documentation

- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md)
- [docs/database/tenancy.md](../../docs/database/tenancy.md)
- [docs/security/authorization.md](../../docs/security/authorization.md)
- [docs/api/conventions.md](../../docs/api/conventions.md) and [docs/api/errors.md](../../docs/api/errors.md)
- [docs/audits/README.md](../..//docs/audits/README.md) — hardening audit reports that inspect tenant-context usage
- Root [SECURITY.md](../../SECURITY.md) — "Authorization and tenant isolation"
- Root [DESIGN.md](../../DESIGN.md) — visual standard for the organisation switcher and the planned selection screen

c