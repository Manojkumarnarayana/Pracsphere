# PR-003-tenancy — CHECKLIST.md

## 1. Purpose

Implementation checklist for **PR-003 — Multi-Tenancy**. A box is ticked only where the item was verified by opening the source file (existence and static content). Items that need a command, a running system or a human decision stay open, as do items the code does not yet satisfy.

---

## 2. Models

- [x] `Tenant` model with `id`, `name`, `slug`, `is_active`, timestamps — `backend/app/models/tenant.py`
- [x] `TenantMembership` model with `tenant_id`, `user_id`, `role`, `is_active`, timestamps — `backend/app/models/tenant_membership.py`
- [x] Foreign keys with `ondelete="CASCADE"` to `tenants.id` and `users.id`
- [x] Unique constraint `uq_tenant_memberships_tenant_user`
- [x] `User.tenant_memberships` relationship — `backend/app/models/user.py`
- [x] Both models exported from `backend/app/models/__init__.py`
- [ ] Membership role restricted to a defined set of values
- [ ] Model and migration agree on how `slug` uniqueness is declared

---

## 3. Migration

- [x] `backend/migrations/versions/0003_multitenancy.py` exists with revision `0003_multitenancy` and `down_revision` `0002_authentication`
- [x] `upgrade()` creates `tenants` and `tenant_memberships` with the indexes and constraints listed in [MIGRATION.md](MIGRATION.md)
- [x] `downgrade()` drops `tenant_memberships` then `tenants`
- [x] No `tenant_id` column added to other tables in this revision
- [ ] `alembic upgrade head` applied on an empty database
- [ ] `alembic downgrade -1` from `0003_multitenancy` verified
- [ ] `alembic heads` shows a single head

---

## 4. Schemas

- [x] `TenantCreate` with `name` (2–200) and `slug` (2–120, `^[a-z0-9-]+$`) — `backend/app/schemas/tenant.py`
- [x] `TenantRead`, `TenantDirectoryRead` and `TenantMemberRead`
- [ ] Update schema for rename / deactivate in this module (rename exists only through `OrganisationSettingsWrite` in the settings module)
- [ ] Name rejected when it is only whitespace

---

## 5. Repository

- [x] `get_tenant`, `get_membership`, `list_user_tenants` — `backend/app/repositories/tenants.py`
- [x] `get_membership` returns active memberships only
- [x] `list_user_tenants` returns active tenants with active memberships, ordered by name (no remaining caller; `list_tenants` builds its own query)
- [ ] Pagination or an upper bound on list queries
- [ ] Tenant-scoped repository base for later modules

---

## 6. Tenant Dependency

- [x] `TenantContext(tenant, membership_role, user, membership)` — `backend/app/core/tenancy.py`
- [x] Missing header → `400`; invalid UUID → `400`
- [x] Unknown or inactive tenant → `404`
- [x] Non-member → `403`; superuser bypass returns role `"superuser"`
- [x] Every registered router module except `health.py`, `auth.py`, `tenants.py` references `get_tenant_context`
- [ ] Superuser bypass limited to explicit administrative flows and logged

---

## 7. Tenant APIs

- [x] `GET /api/v1/tenants` — `list_tenants` (`include_inactive`, role and entity / client counts)
- [x] `POST /api/v1/tenants` — `create_tenant`, creator stored as `owner`
- [x] `GET /api/v1/tenants/{tenant_id}` — `get_tenant_for_user`
- [x] `GET /api/v1/tenants/{tenant_id}/members` — `list_members`
- [x] `GET /api/v1/tenant-context` — `tenant_context`
- [x] Both routers registered in `backend/app/api/router.py` under `/api/v1`
- [ ] Duplicate slug returns `409` (flush is outside the `try` block)
- [ ] `tenant-context` declares a `response_model`
- [ ] Deactivate / reactivate routes (rename exists only as `PUT /api/v1/settings/organisation`)
- [ ] Authorization policy for tenant creation
- [ ] Audit record for tenant creation

---

## 8. Membership Checks

- [x] Path-addressed tenant routes call `get_membership` for the caller
- [x] Inactive memberships grant no access (`get_membership` filter)
- [ ] `GET /tenants/{tenant_id}` refuses inactive tenants
- [ ] `404` and `403` no longer reveal tenant existence
- [ ] Last-owner protection

---

## 9. CLI

- [x] `backend/scripts/create_tenant.py` creates a tenant and an `owner` membership for an existing user
- [ ] CLI applies the same slug rules as the API
- [ ] CLI run verified against a database

---

## 10. Frontend

- [x] Tenant store with `activeTenant`, `tenants` and actions — `frontend/src/store/tenantStore.ts`
- [x] Active tenant persisted under `pracroc-tenant`
- [x] `X-Tenant-ID` set by the request interceptor — `frontend/src/api/client.ts`
- [x] `listTenants`, `listTenantDirectory`, `createTenant`, `getTenantContext` — `frontend/src/api/tenants.ts`
- [x] Tenants loaded and first tenant selected after login — `frontend/src/features/auth/AuthBootstrap.tsx`
- [x] Organisation switcher in the sidebar clears the query cache on switch — `frontend/src/components/navigation/Sidebar.tsx`
- [x] `useTenantQuery` hook — `frontend/src/hooks/useTenantQuery.ts`
- [x] Tenant selector component exists — `frontend/src/components/tenant/TenantSelector.tsx` (not imported anywhere)
- [x] Route `#organisations` registered in `frontend/src/App.tsx`
- [x] Select Organisation screen wired to `listTenantDirectory()` — `frontend/src/pages/shell/SelectOrganisationPage.tsx`
- [x] Create Organisation modal calling `createTenant()` (maps `409` to a message)
- [ ] Empty state when the user has no organisation outside `#organisations` (only that page shows one; no redirect)
- [ ] Last-accessed time and workspace type on organisation cards (no API data)
- [ ] `clearTenantState()` called on sign-out
- [ ] Stored active tenant reconciled with the loaded list
- [ ] Tenant load errors shown to the user
- [ ] All pages re-load on organisation switch (`useTenantQuery` adopted by many pages; others such as `BillingDashboardPage.tsx` still fetch in `useEffect`)
- [ ] Unused `TenantSelector.tsx` removed or unified with the sidebar switcher
- [ ] Screen checked against `specs/mockscreens/01-global-shell/1.9 select-organisation.png` and `DESIGN.md`

---

## 11. Tests

- [x] `backend/tests/test_tenancy_unit.py` exists with two model tests
- [x] `test_tenant_context_carries_caller_and_membership` exists in `backend/tests/test_security_hardening.py`
- [x] Tenant-context exemption rules tested in `backend/tests/test_audit_rules.py`
- [x] `backend/tests/test_shell_tenants_directory.py` exists with four directory-listing tests (handler called directly)
- [ ] Denial-path tests for `get_tenant_context`
- [ ] API tests for the five routes
- [ ] Two-tenant cross-tenant denial test
- [ ] Database constraint tests
- [ ] Frontend tests for store, interceptor, bootstrap, switcher and Select Organisation page
- [ ] `python -m pytest -q` run and recorded
- [ ] `npx tsc --noEmit`, `npm run build`, `npm run test` run and recorded

---

## 12. Documentation

- [x] Twelve spec files present in `specs/PR-003-tenancy`
- [x] `X-Tenant-ID` contract documented in [API.md](API.md)
- [x] Known gaps listed in [README.md](README.md)
- [ ] `docs/architecture/multi-tenancy.md` and `docs/database/tenancy.md` reviewed for consistency with this folder

---

## 13. Acceptance

- [ ] Manual smoke script in [TESTING.md](TESTING.md) section 6 completed
- [ ] Evidence listed in [ACCEPTANCE.md](ACCEPTANCE.md) section 13 captured
- [ ] Sign-off table in [ACCEPTANCE.md](ACCEPTANCE.md) completed

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.

