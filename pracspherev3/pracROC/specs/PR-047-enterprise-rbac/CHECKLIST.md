# PR-047-enterprise-rbac — CHECKLIST.md

## 1. Purpose

Implementation checklist for Enterprise RBAC. Items are ticked only when verified by opening the source file in the
working tree; runtime items (migrations, tests, builds, smoke, sign-off) stay open because nothing was executed.

---

## 2. Backend models

- [x] `backend/app/models/rbac_permission.py` — `RbacPermission`, `uq_rbac_permission_code`
- [x] `backend/app/models/rbac_role.py` — `RbacRole`, `tenant_id` indexed, `uq_rbac_role_tenant_code`
- [x] `backend/app/models/rbac_permission_set.py` — `RbacPermissionSet`, `uq_rbac_permission_set_tenant_code`
- [x] `backend/app/models/rbac_permission_set_item.py` — `RbacPermissionSetItem`, `uq_rbac_permission_set_item`
- [x] `backend/app/models/rbac_role_permission.py` — `RbacRolePermission`, scope columns, `uq_rbac_role_permission_scope`
- [x] `backend/app/models/rbac_membership_role.py` — `RbacMembershipRole`, `uq_rbac_membership_role`
- [x] `backend/app/models/rbac_history.py` — `RbacHistory`
- [x] All seven exported from `backend/app/models/__init__.py`
- [ ] `relationship()` definitions or a service layer (none; Planned)

## 3. Migration

- [x] `backend/migrations/versions/0047_enterprise_rbac.py` with `revision = "0047_enterprise_rbac"`, `down_revision = "0046_integrations"`
- [x] Seven `create_table` calls, FKs with `ondelete="CASCADE"`, six unique constraints, 11 indexes
- [x] `downgrade()` drops the seven tables in reverse order
- [ ] Index for `rbac_permission_set_items.permission_id` (missing; follow-up revision Planned)
- [ ] `alembic upgrade head` / `alembic downgrade -1` executed on a scratch database

## 4. Schemas

- [x] `backend/app/schemas/rbac.py` — Create/Read/Update models for permission, role, set, grant, binding; `RbacEffectivePermission`, `RbacHistoryRead`, `RbacMatrixRole`, `RbacMatrixGrant`, `RbacMatrixRead`
- [x] Length limits on codes and names; `tenant_id` never accepted from the client

## 5. Authorization core

- [x] `backend/app/core/rbac.py` — `effective_permission_codes` (tenant + membership filtered, no `user_id`), `require_permission_code` (owner/superuser bypass, 403 `Missing permission: <code>`)
- [x] `backend/app/core/permissions.py` (PR-004 `require_permission`) left intact and unrelated
- [ ] A FastAPI dependency wrapping `require_permission_code` (Planned)
- [ ] At least one module router enforcing an RBAC code (none; 41 routers use local `require_admin`) (Planned)
- [ ] Scope (`scope_type` / `scope_reference` / `conditions_json`) evaluation (Planned)
- [ ] Permission sets included in evaluation (Planned)
- [ ] Decision on `tenant_memberships.role_id` vs `rbac_membership_roles` (Planned)

## 6. Router

- [x] `backend/app/api/v1/rbac.py` registered in `backend/app/api/router.py` under `/api/v1`
- [x] 16 routes: matrix; permissions list/create; roles list/create/get/patch; permission-sets list/create; role permissions list/grant/revoke; membership roles list/assign; effective-permissions; history
- [x] `require_rbac_admin` on every mutation and on the matrix
- [x] `require_platform_admin` on catalog create; `system_defined` downgrade on role create
- [x] `require_role_editable` on patch / grant / revoke
- [x] Tenant filter on every query of a tenant-owned `rbac_*` table (`rbac_permissions` is global by design); cross-tenant ids → 404 / 400
- [x] `IntegrityError` → 409 with specific `detail`
- [x] History rows for role create / update / deactivate, grant, revoke, membership assign
- [ ] Actor and `event_at` on `MEMBERSHIP_ROLE_ASSIGNED` (missing)
- [ ] History for permission and permission-set creation (missing)
- [ ] `DELETE /rbac/memberships/{membership_id}/roles/{binding_id}` (Planned)
- [ ] Permission-set item endpoints (Planned)
- [ ] Pagination on list routes (Planned)
- [ ] Remove the unused `effective_permission_codes` import or use it in `get_effective_permissions`

## 7. Seeding and bootstrap

- [ ] Idempotent seed for `rbac_permissions` (none; `backend/scripts/seed_permissions.py` seeds PR-004 `permissions`) (Planned)
- [ ] Per-tenant system-role bootstrap (Planned)

## 8. Frontend

- [x] `frontend/src/api/rbac.ts` — six GET wrappers and matching types
- [x] `frontend/src/App.tsx` — `#rbac`, `#rbac/permissions`, pattern `#rbac/<id>`
- [x] `frontend/src/app/navigation.ts` — Users & Access → Roles, Permissions Matrix
- [x] `frontend/src/pages/rbac/RbacDashboardPage.tsx` — wired, read-only
- [x] `frontend/src/pages/rbac/RbacRoleDetailsPage.tsx` — wired, read-only
- [x] `frontend/src/pages/rbac/PermissionsMatrixPage.tsx` — exists as `PendingScreen` placeholder
- [ ] Permissions Matrix wired to `GET /rbac/matrix` with Save / Reset / Copy actions (Planned)
- [ ] Create / Edit / Duplicate role, grant / revoke, assign-role UI (Planned)
- [ ] `getRbacMatrix`, create / patch / delete / assign / history client functions (Planned)
- [ ] `useTenantQuery` caching and `QueryState` loading / empty / error states (Planned)
- [ ] Pages rebuilt on `Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar` per `DESIGN.md` (Planned)
- [ ] Permission-aware rendering using `can_edit_system_roles` / effective permissions (Planned)
- [ ] `npx tsc --noEmit`, `npm run build`, `npm run test` executed

## 9. Tests

- [x] `backend/tests/test_rbac_models.py` (5 tests)
- [x] `backend/tests/test_rbac_tenant_isolation.py` (2 static tests)
- [x] `backend/tests/test_access_rbac_matrix.py` (15 fake-session handler tests) with `tests/access_slice_fakes.py`
- [x] Catalog-guard tests in `backend/tests/test_security_hardening.py`
- [ ] `TestClient` API tests for all 16 routes incl. 401 / 400 / 403 / 404 / 409 (Planned)
- [ ] DB-backed cross-tenant effective-permissions test (Planned)
- [ ] Frontend unit / e2e tests for the three pages (Planned)
- [ ] `python -m pytest` executed

## 10. Documentation

- [x] 12 spec documents in `specs/PR-047-enterprise-rbac/` consistent with root `SECURITY.md` and `CHANGELOG.md`
- [x] Mock screens referenced: `specs/mockscreens/23-users-access/23.4 roles.png`, `23.3 permissions-matrix.png` and their prompts
- [x] `docs/security/authorization.md` describes the two models ("PR-004 `require_permission(code)`", "PR-047 enterprise RBAC") and a target design (maintained by another writer)

## 11. Acceptance

- [ ] Manual smoke script in TESTING.md §6 executed and evidence captured
- [ ] ACCEPTANCE.md criteria verified and sign-off table completed

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
