# PR-003-tenancy — REQUIREMENTS.md

## 1. Purpose

This document lists the testable requirements for **PR-003 — Multi-Tenancy** of **PracROC** and records, for each one, whether the working tree meets it. Status values: `Built`, `Partial`, `Planned`. Statuses come from a static review on 2026-10-03; nothing was executed.

Requirement code for this batch: `TNT`.

---

## 2. Scope

Backend: `tenants` table, `tenant_memberships` table, active-tenant dependency, tenant repository helpers, tenant APIs, membership listing, cross-tenant denial tests.

Frontend: tenant state store, active-tenant persistence, organisation selector, `X-Tenant-ID` request header, state for a user with no organisation.

Roles, permissions, invitations and member administration are specified in [PR-004-users-access](../PR-004-users-access/README.md).

---

## 3. Database requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-DB-001 | A `tenants` table must exist with a UUID primary key, `name`, a globally unique `slug`, `is_active` and timestamps. | Built | `backend/migrations/versions/0003_multitenancy.py`, `backend/app/models/tenant.py` |
| REQ-TNT-DB-002 | A `tenant_memberships` table must link `tenant_id` and `user_id` by foreign keys with `ON DELETE CASCADE`. | Built | same migration; `backend/app/models/tenant_membership.py` |
| REQ-TNT-DB-003 | A user must have at most one membership per tenant. | Built | `uq_tenant_memberships_tenant_user` |
| REQ-TNT-DB-004 | `tenant_memberships.tenant_id` and `user_id` must each be indexed. | Built | `ix_tenant_memberships_tenant_id`, `ix_tenant_memberships_user_id` |
| REQ-TNT-DB-005 | Membership role must be constrained to the supported set of values. | Planned | `role` is `String(50)` with no check constraint |
| REQ-TNT-DB-006 | Model metadata and migration must describe the same constraints and indexes. | Partial | `slug`: model `unique=True, index=True` vs migration `uq_tenants_slug` + non-unique `ix_tenants_slug` |
| REQ-TNT-DB-007 | Every tenant-owned table introduced by later batches must carry a non-null, indexed `tenant_id`. | Partial | convention followed by later model files; integrity findings are tracked in `docs/audits/pr055-database-integrity.md` |

---

## 4. Backend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-BE-001 | A dependency must resolve the active tenant from `X-Tenant-ID` and return the tenant, the caller, the caller's membership and role. | Built | `get_tenant_context` in `backend/app/core/tenancy.py` |
| REQ-TNT-BE-002 | A missing or empty header must be rejected with `400`. | Built | same, "X-Tenant-ID header is required" |
| REQ-TNT-BE-003 | A header that is not a UUID must be rejected with `400`. | Built | same, "Invalid tenant ID" |
| REQ-TNT-BE-004 | An unknown or inactive tenant must be rejected with `404`. | Built | same, "Tenant not found" |
| REQ-TNT-BE-005 | A caller without an active membership must be rejected with `403`, unless the caller is a superuser. | Built | same, "Tenant access denied" |
| REQ-TNT-BE-006 | Repository helpers must return only active memberships and, for listings, only active tenants. | Built | `get_membership`, `list_user_tenants` in `backend/app/repositories/tenants.py` |
| REQ-TNT-BE-007 | Creating a tenant must create the tenant and the creator's `owner` membership in one transaction. | Built | `create_tenant` in `backend/app/api/v1/tenants.py` (single `commit`) |
| REQ-TNT-BE-008 | A duplicate slug must return `409` with the shared error body. | Partial | `409` is raised only for an `IntegrityError` at `commit`; the insert is flushed earlier, outside the `try` block |
| REQ-TNT-BE-009 | Tenant name and slug must be normalised (trimmed; slug lower-case) before storage. | Built | `payload.name.strip()`, `payload.slug.strip().lower()` |
| REQ-TNT-BE-010 | A command-line helper must create the first tenant and owner for an existing user. | Built | `backend/scripts/create_tenant.py` |
| REQ-TNT-BE-011 | A tenant must be updatable (rename) and deactivatable by its owner. | Partial | rename only through `PUT /api/v1/settings/organisation` (`backend/app/api/v1/settings.py`, `owner` / `admin` / superuser); no deactivate route |
| REQ-TNT-BE-012 | A tenant must always keep at least one active owner. | Planned | no check in this module |
| REQ-TNT-BE-013 | Tenant list and member list must be paginated or bounded. | Planned | flagged by `docs/audits/pr057-performance-query-hardening.md` |

---

## 5. API requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-API-001 | `GET /api/v1/tenants` must return the caller's active tenants ordered by name (deactivated ones only on request), with the caller's role. | Built | `list_tenants` (`include_inactive`, `TenantDirectoryRead`) |
| REQ-TNT-API-002 | `POST /api/v1/tenants` must accept `name` and `slug`, return `201` and the created tenant. | Built | `create_tenant`, `TenantCreate`, `TenantRead` |
| REQ-TNT-API-003 | `GET /api/v1/tenants/{tenant_id}` must return the tenant only to a member or a superuser. | Built | `get_tenant_for_user` |
| REQ-TNT-API-004 | `GET /api/v1/tenants/{tenant_id}/members` must return memberships only to a member or a superuser. | Built | `list_members` |
| REQ-TNT-API-005 | `GET /api/v1/tenant-context` must return the resolved tenant and the caller's role. | Built | `backend/app/api/v1/tenant_context.py` |
| REQ-TNT-API-006 | Every route must declare an explicit response model. | Partial | `tenant_context` returns a plain dict (medium finding in `docs/audits/pr054-api-contract_validation.md`) |
| REQ-TNT-API-007 | Every route must require a valid Bearer access token. | Built | all five depend on `get_current_user` directly or through `get_tenant_context` |
| REQ-TNT-API-008 | Errors must use the shared body `detail` + `error{code,message,request_id}`. | Built | `backend/app/core/exceptions.py` handlers apply to all `HTTPException`s |

---

## 6. Tenancy requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-TEN-001 | Every router that reads or writes tenant-owned data must depend on `get_tenant_context`. | Built | every registered router module except `health.py`, `auth.py`, `tenants.py` references it; enforced by `test_every_other_route_module_resolves_tenant_context` in `backend/tests/test_audit_rules.py` |
| REQ-TNT-TEN-002 | Every query on a tenant-owned table must filter on `tenant_id == context.tenant.id`. | Partial | convention in handlers; checked by source inspection only |
| REQ-TNT-TEN-003 | A route that addresses a tenant by path must verify the caller's active membership in that tenant. | Built | `get_membership` calls in `tenants.py`; rule `membership_path_param` in `scripts/audit/audit_rules.py` |
| REQ-TNT-TEN-004 | A reference to another record supplied in a request body must be validated as belonging to the active tenant. | Planned | outside this module; not provided as a shared helper |
| REQ-TNT-TEN-005 | Isolation must not depend on the client: a forged `X-Tenant-ID` must yield `403` or `404`. | Built | `get_tenant_context` |

---

## 7. Security requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-SEC-001 | Membership must be re-verified on every request; nothing about the tenant may be trusted from the token or the client. | Built | `get_tenant_context` queries on each call |
| REQ-TNT-SEC-002 | An inactive membership or inactive tenant must grant no access through the header path. | Built | `get_membership` filters `is_active`; `get_tenant_context` checks `tenant.is_active` |
| REQ-TNT-SEC-003 | `GET /tenants/{tenant_id}` must not serve an inactive tenant. | Planned | `get_tenant_for_user` does not check `is_active` |
| REQ-TNT-SEC-004 | Superuser bypass must be limited to explicit administrative flows. | Planned | bypass applies to every tenant-scoped route |
| REQ-TNT-SEC-005 | Tenant creation must be governed by an explicit authorization policy. | Planned | any authenticated user may create tenants |
| REQ-TNT-SEC-006 | CORS must allow the `X-Tenant-ID` request header for configured origins only. | Built | `allow_headers` in `backend/app/main.py` |
| REQ-TNT-SEC-007 | Responses must not reveal whether a tenant id exists to a non-member. | Planned | `404` (unknown) and `403` (non-member) are distinguishable |

---

## 8. Audit requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-AUD-001 | Tenant creation must be recorded with actor, tenant id, time and request id. | Planned | no audit write in `create_tenant` |
| REQ-TNT-AUD-002 | Tenant deactivation and reactivation must be recorded. | Planned | no such operation |
| REQ-TNT-AUD-003 | Each use of the superuser bypass must be recorded. | Planned | no logging in `get_tenant_context` |

---

## 9. Frontend requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-FE-001 | A tenant store must hold the tenant list and the active tenant. | Built | `frontend/src/store/tenantStore.ts` |
| REQ-TNT-FE-002 | The active tenant must persist across reloads. | Built | `persist` with key `pracroc-tenant` |
| REQ-TNT-FE-003 | The API client must send `X-Tenant-ID` on every request while a tenant is active. | Built | request interceptor in `frontend/src/api/client.ts` |
| REQ-TNT-FE-004 | After login the app must load the caller's tenants and select one when none is active. | Built | `frontend/src/features/auth/AuthBootstrap.tsx` |
| REQ-TNT-FE-005 | The user must be able to switch organisation from the shell. | Built | `OrganisationSwitcher` in `frontend/src/components/navigation/Sidebar.tsx` |
| REQ-TNT-FE-006 | Switching organisation must discard cached data of the previous organisation. | Partial | `queryClient.clear()` on switch; pages holding rows in component state do not re-load |
| REQ-TNT-FE-007 | A Select Organisation screen must list organisations as cards and open the chosen one. | Built | `frontend/src/pages/shell/SelectOrganisationPage.tsx` (`listTenantDirectory()`, `open()`) |
| REQ-TNT-FE-008 | The user must be able to create an organisation from the UI. | Built | Create Organisation modal in `SelectOrganisationPage.tsx` calling `createTenant()` |
| REQ-TNT-FE-009 | A user with no organisation must see a dedicated empty state with a way forward. | Partial | `#organisations` shows "You are not a member of any organisation yet" with Create Organisation; other pages show no such state and do not redirect |
| REQ-TNT-FE-010 | Sign-out must clear tenant state. | Planned | `clearTenantState()` is never called |
| REQ-TNT-FE-011 | A persisted active tenant that is no longer in the caller's list must be replaced. | Planned | `AuthBootstrap` keeps any existing `activeTenant` |
| REQ-TNT-FE-012 | Tenant-scoped queries must include the tenant id in their cache key. | Partial | `useTenantQuery` used by `Topbar.tsx`, `DashboardPage.tsx` and many module pages; pages such as `frontend/src/pages/billing/BillingDashboardPage.tsx` still fetch in `useEffect` |

---

## 10. Test requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-TEST-001 | Model construction tests for `Tenant` and `TenantMembership`. | Built | `backend/tests/test_tenancy_unit.py` |
| REQ-TNT-TEST-002 | Test that `get_tenant_context` returns the caller and membership. | Built | `test_tenant_context_carries_caller_and_membership` in `backend/tests/test_security_hardening.py` |
| REQ-TNT-TEST-003 | Tests for each denial path of `get_tenant_context` (400, 400, 404, 403) and the superuser bypass. | Planned | none |
| REQ-TNT-TEST-004 | HTTP tests for the five routes including duplicate slug and validation errors. | Planned | none |
| REQ-TNT-TEST-005 | Two-tenant test proving a member of tenant A cannot read tenant B through any tenant route. | Partial | `backend/tests/test_shell_tenants_directory.py` covers the directory listing only (handler called directly); no test for `get_tenant_context`, `GET /tenants/{tenant_id}` or `/members` |
| REQ-TNT-TEST-006 | Source-level rule that every tenant-data router resolves tenant context. | Built | `backend/tests/test_audit_rules.py` |
| REQ-TNT-TEST-007 | Frontend tests for header injection, bootstrap selection and switch behaviour. | Planned | none |

---

## 11. Documentation requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-TNT-DOC-001 | The spec folder must hold the 12 standard files describing target and as-built state. | Built | this folder |
| REQ-TNT-DOC-002 | The `X-Tenant-ID` contract must be documented for API consumers. | Built | [API.md](API.md) |
| REQ-TNT-DOC-003 | The rule "every tenant-owned table carries `tenant_id`" must be documented for later batches. | Built | [DATABASE.md](DATABASE.md), [SECURITY.md](SECURITY.md) |

---

## 12. Summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| Database (7) | 4 | 2 | 1 |
| Backend (13) | 9 | 2 | 2 |
| API (8) | 7 | 1 | 0 |
| Tenancy (5) | 3 | 1 | 1 |
| Security (7) | 3 | 0 | 4 |
| Audit (3) | 0 | 0 | 3 |
| Frontend (12) | 7 | 3 | 2 |
| Test (7) | 3 | 1 | 3 |
| Documentation (3) | 3 | 0 | 0 |

