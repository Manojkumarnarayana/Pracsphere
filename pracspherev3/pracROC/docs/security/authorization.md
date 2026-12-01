# Authorization

How PracROC decides what an authenticated caller may do inside a tenant: tenant resolution, the three authorization mechanisms present in the code, which routers use which, superuser and owner rules, and the target permission model. It is for backend and frontend engineers and for reviewers checking privilege boundaries. The policy summary is in the root [SECURITY.md](../../SECURITY.md); identity is covered in [authentication.md](authentication.md).

---

## Tenant resolution (applies to every tenant route)

`backend/app/core/tenancy.py:get_tenant_context` depends on `get_current_user` and returns:

```python
TenantContext(tenant, membership_role, user, membership)
```

| Condition | Result |
|---|---|
| `X-Tenant-ID` header missing | `400 X-Tenant-ID header is required` |
| Header is not a UUID | `400 Invalid tenant ID` |
| Tenant unknown or `is_active = false` | `404 Tenant not found` |
| No active `tenant_memberships` row and caller not `is_superuser` | `403 Tenant access denied` |
| Superuser without membership | `membership_role = "superuser"`, `membership = None` |
| Otherwise | `membership_role = tenant_memberships.role` (`String(50)`, default `member`) |

`get_membership` in `backend/app/repositories/tenants.py` filters on `is_active = true`, so deactivating a membership removes access on the next request. Routers then filter every query on `context.tenant.id`. Tenant-isolation tests exist per module (for example `backend/tests/test_rbac_tenant_isolation.py`, `test_security_tenant_isolation.py`); none were executed in this review.

Routes that run before a tenant is chosen: `/api/v1/auth/*` (caller-scoped) and `/api/v1/tenants` (directory and creation; a route that addresses a tenant by path checks membership or `is_superuser`). `POST /api/v1/tenants` lets any authenticated user create a tenant and makes them its `owner`.

---

## Current implementation: three mechanisms

### 1. Membership-role checks (in use)

Each module router defines a local helper that allows mutations only when `context.membership_role` is in `{"owner", "admin", "superuser"}` and raises `403` otherwise. Reads generally need only tenant membership.

| Helper | Routers |
|---|---|
| `require_admin(context)` | `ai_compliance`, `ai_drafting`, `ai_extraction`, `ai_form_checker`, `annual_filings`, `automation`, `billing`, `client_portal`, `communications`, `compliance`, `compliance_calendar`, `directors_kmp`, `document_templates`, `documents`, `dsc`, `event_filings`, `filing_references`, `filings`, `financial_statements`, `financial_years`, `fixed_assets`, `integrations`, `llp_compliance`, `mca_forms`, `mca_integration`, `meetings`, `production_readiness`, `professionals`, `public_documents`, `regulatory_updates`, `release_acceptance`, `reports`, `resolutions`, `schemes`, `share_capital`, `share_certificates`, `shareholders`, `statutory_registers`, `validation`, `work`, `xbrl` |
| `require_client_admin` | `clients` |
| `require_entity_admin` | `entities` |
| `require_company_admin` | `company_master` |
| `require_llp_admin` | `llp_master` |
| `_require_access_admin` | `access` |
| `require_security_admin` | `security` |
| `require_observability_admin` | `observability` |
| `require_settings_admin` (`SETTINGS_ADMIN_ROLES`) | `settings` |
| `require_rbac_admin`, `require_platform_admin`, `require_role_editable` | `rbac` |
| none (membership or caller only) | `notifications`, `search`, `mca_intelligence`, `tenant_context`, `tenants`, `auth`, `health` |

All routers live in `backend/app/api/v1/` and are registered in `backend/app/api/router.py`. Exceptions inside routers that use a helper:

- `work.py`: `POST /tasks`, `PATCH /tasks/{task_id}`, `POST /tasks/{task_id}/reviews` and `POST /tasks/{task_id}/approvals` do not call `require_admin`; any member may set review and approval status (a known gap in SECURITY.md). `require_tenant_member` there only validates that an assignee is an active member.
- `security.py`: all `GET` routes (`/security/audit-events`, `/security/events`, `/security/events/{event_id}`, `/security/access-reviews`, `/security/history`) need only membership.

### 2. PR-004 `require_permission(code)` (defined, not used by any router)

`backend/app/core/permissions.py:require_permission(permission_code)` returns a dependency that allows `owner` and `superuser`, then checks that the caller's own `membership.role_id` maps through `role_permissions` to a `permissions.code` in a `roles` row of the same tenant. It evaluates only the caller's membership (tested by `test_permission_check_uses_only_the_callers_role` in `backend/tests/test_security_hardening.py`). A repository-wide search finds no router that uses it.

### 3. PR-047 enterprise RBAC (catalogue and evaluation, not enforcement)

Tables: `rbac_permissions` (platform-wide catalogue), `rbac_roles`, `rbac_role_permissions` (with `scope_type`, `scope_reference`), `rbac_permission_sets`, `rbac_permission_set_items`, `rbac_membership_roles`, `rbac_history` (migration `0047_enterprise_rbac.py`).

- `backend/app/core/rbac.py:effective_permission_codes(db, tenant_id, membership_id)` returns codes for one membership in one tenant, from active roles and active permissions only.
- `require_permission_code(...)` allows `owner` and `superuser` and otherwise raises `403 Missing permission: <code>`. No router calls it; `rbac.py` imports `effective_permission_codes` but computes its own query in `GET /rbac/effective-permissions`.
- The `rbac` router manages the catalogue: `/rbac/matrix`, `/rbac/permissions`, `/rbac/roles`, `/rbac/roles/{role_id}`, `/rbac/permission-sets`, `/rbac/roles/{role_id}/permissions`, `/rbac/roles/{role_id}/permissions/{grant_id}`, `/rbac/memberships/{membership_id}/roles`, `/rbac/effective-permissions`, `/rbac/history`.

Two role vocabularies therefore coexist (`roles` from PR-004 assigned through `tenant_memberships.role_id`, and `rbac_roles` assigned through `rbac_membership_roles`), and neither drives enforcement. Enforcement is the coarse `membership_role` string.

---

## Superuser and owner rules

| Rule | Where |
|---|---|
| `users.is_superuser` bypasses tenant membership and is treated as role `superuser` | `get_tenant_context` |
| `owner` and `superuser` pass every PR-004 / PR-047 permission check | `require_permission`, `require_permission_code`, `GET /rbac/effective-permissions` |
| Only a platform administrator (`is_superuser`) may write `rbac_permissions` or change a `system_defined` role | `require_platform_admin`, `require_role_editable` in `rbac.py` |
| Only an `owner` or `superuser` may modify an owner's membership | `update_member` in `access.py` (`test_admin_cannot_modify_owner_membership`) |
| A member cannot deactivate their own membership | `update_member` in `access.py` |
| Role assignment must reference a role of the same tenant | `update_member` (`Role.tenant_id == context.tenant.id`) |

Superuser actions are not separately audited or time-limited; a superuser can act in any tenant through the normal API.

---

## Frontend

- `frontend/src/app/permissions.ts` contains only `export const permissions = {} as const`. There is no permission-aware UI helper.
- The UI does not hide or disable actions by role; a `member` sees admin buttons and receives `403` from the API. The API is the only enforcement point, which is correct, but the experience is poor.
- `frontend/src/api/client.ts` sends `X-Tenant-ID` from `useTenantStore` on every request.

---

## Target design

1. **One model.** Retire the PR-004 `roles` / `permissions` path or migrate it into PR-047 `rbac_*` tables, and keep `tenant_memberships.role` only as a bootstrap value.
2. **Enforce permission codes.** Replace each local `require_*_admin` with a dependency built on `require_permission_code`, using module codes such as `<module>.read`, `<module>.write`, `<module>.approve`, `<module>.file` (names to be fixed in the catalogue seeded by `backend/scripts/seed_permissions.py`).
3. **Separation of duties.** Distinct permissions for prepare, review, approve and file; the approver must differ from the maker on filings, task approvals and AI-derived data acceptance.
4. **Scoped grants.** Honour `scope_type` / `scope_reference` so a user can be limited to a client or entity.
5. **Restrict sensitive reads.** Security events, audit events, login history and DSC custody details behind dedicated read permissions.
6. **Superuser hygiene.** Audit every superuser action with the target tenant; consider break-glass elevation instead of a permanent flag.
7. **Tenant creation control.** Gate `POST /tenants` behind platform policy (invitation, plan or superuser).
8. **Permission-aware UI.** Load `GET /rbac/effective-permissions` after tenant selection, cache it in a store, and expose `can(code)` from `app/permissions.ts` to hide or disable actions.

---

## Related

- [SECURITY.md](../../SECURITY.md)
- [Security model](security-model.md), [Authentication](authentication.md), [Audit logging](audit-logging.md)
- [Multi-tenancy architecture](../architecture/multi-tenancy.md)
- [PR-003 Tenancy](../../specs/PR-003-tenancy/README.md), [PR-004 Users and access](../../specs/PR-004-users-access/README.md), [PR-047 Enterprise RBAC](../../specs/PR-047-enterprise-rbac/README.md), [PR-056 Security and auth hardening](../../specs/PR-056-security-auth-hardening/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
