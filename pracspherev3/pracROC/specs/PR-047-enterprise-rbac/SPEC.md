# PR-047-enterprise-rbac — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-047-enterprise-rbac |
| Name | Enterprise RBAC |
| Product | PracROC |
| Status | Partial — schema, router, evaluation helpers and read-only admin UI built; router adoption, seeding, scope evaluation and matrix UI not built |
| Priority | High (prerequisite for PR-048 audit & security and for maker-checker enforcement) |
| Type | Platform / security feature batch |
| Dependencies | PR-002-authentication, PR-003-tenancy, PR-004-users-access |

---

## 2. Purpose

Give each tenant a configurable permission model that is fine enough to express "who may do what, on which
module, for which entity" without hard-coding role names into every router, and make every authorization
decision answerable from one membership inside one tenant. The batch delivers the data model, the evaluator,
an administration API and the first admin screens; module routers are meant to adopt the evaluator progressively.

---

## 3. Objectives

1. A platform-wide permission catalog with stable codes (`rbac_permissions`), writable only by platform administrators.
2. Tenant-scoped roles (`rbac_roles`) with a protected `system_defined` baseline.
3. Role-permission grants that can carry scope metadata (`scope_type`, `scope_reference`, `conditions_json`).
4. Many roles per membership (`rbac_membership_roles`) instead of the single `tenant_memberships.role_id` of PR-004.
5. Permission sets (`rbac_permission_sets`, `rbac_permission_set_items`) as reusable bundles.
6. One evaluator, `effective_permission_codes`, that never aggregates across memberships or tenants.
7. A history of access changes (`rbac_history`).
8. Admin UI: roles list, role details, permissions matrix.

---

## 4. Scope

**In**: the seven `rbac_*` tables; `backend/app/core/rbac.py`; router `backend/app/api/v1/rbac.py`; schemas
`backend/app/schemas/rbac.py`; migration `0047_enterprise_rbac`; pages under `frontend/src/pages/rbac/`; client
`frontend/src/api/rbac.ts`; tests named `test_rbac_*` and `test_access_rbac_matrix.py`.

**Out**: SSO, organisation policies, delegated admin (master plan items not started); removal of the PR-004 model;
immutable audit trail (PR-048); frontend permission-aware rendering helper.

---

## 5. Domain model and business rules

### 5.1 Concepts

| Concept | Table | Key rules as built |
|---|---|---|
| Permission | `rbac_permissions` | Global (no `tenant_id`). `permission_code` unique, stored lower-cased; `module_code` stored upper-cased. Flags `system_defined`, `active`. Only `is_superuser` users may create. |
| Role | `rbac_roles` | Tenant-scoped; `role_code` upper-cased, unique per tenant. `system_defined` can be set only by a platform admin and system roles can be edited only by a platform admin. Flag `active`. |
| Permission set | `rbac_permission_sets` | Tenant-scoped; `set_code` upper-cased, unique per tenant. |
| Permission-set item | `rbac_permission_set_items` | Tenant-scoped link set → permission. No endpoint; not evaluated. |
| Grant | `rbac_role_permissions` | Tenant-scoped link role → permission with `scope_type` (default `TENANT`, upper-cased), `scope_reference` (default `*`), `conditions_json`. Unique per (role, permission, scope_type, scope_reference). Only active permissions may be granted. |
| Membership role | `rbac_membership_roles` | Tenant-scoped link `tenant_memberships` → role. Membership must belong to the current tenant; role must be active and belong to the current tenant. Unique per (membership, role). |
| History | `rbac_history` | Tenant-scoped event log; free-text `event_type`, `subject_type`, `subject_reference`, `actor_reference`, `details_json`. |

### 5.2 Principles (from the original batch, retained)

1. Every authorization decision is made in the current tenant context.
2. Permissions from memberships in other tenants must never be aggregated.
3. Owner/superuser bypass behaviour is explicit.
4. Roles are tenant-scoped unless marked system-defined.
5. Permissions are stable codes.
6. Permission sets group permissions without replacing roles.
7. Optional module/entity scope metadata can narrow grants.
8. Access changes are auditable.

### 5.3 Status and constant values in code

- `scope_type` default `"TENANT"`, `scope_reference` default `"*"` (model and migration server defaults). No enum is enforced; any upper-cased string is accepted.
- History `event_type` values written by the router: `ROLE_CREATED`, `ROLE_UPDATED`, `ROLE_DEACTIVATED`,
  `ROLE_PERMISSION_GRANTED`, `ROLE_PERMISSION_REVOKED`, `MEMBERSHIP_ROLE_ASSIGNED`. `subject_type` values: `ROLE`, `MEMBERSHIP`.
- Bypass sets: `require_permission_code` and `GET /rbac/effective-permissions` bypass for `membership_role in {"owner", "superuser"}`;
  `require_rbac_admin` admits `{"owner", "admin", "superuser"}`; `require_platform_admin` requires `context.user.is_superuser`.
- Permission code examples proposed by the batch (none seeded, none referenced by code): `clients.read`, `clients.write`,
  `entities.read`, `entities.write`, `filings.read`, `filings.write`, `compliance.read`, `compliance.write`, `billing.read`,
  `billing.write`, `reports.read`, `reports.write`, `settings.rbac.manage`.

### 5.4 Relationship to the PR-004 model

| Aspect | PR-004 (`access`) | PR-047 (`rbac`) |
|---|---|---|
| Tables | `roles(tenant_id, name, is_system)`, `permissions(code)`, `role_permissions` | `rbac_roles`, `rbac_permissions`, `rbac_role_permissions`, plus sets, membership roles, history |
| Role ↔ membership | `tenant_memberships.role_id` (one role, FK `SET NULL`) | `rbac_membership_roles` (many roles) |
| Evaluator | `core/permissions.py:require_permission(code)` — FastAPI dependency factory, reads `context.membership.role_id` | `core/rbac.py:require_permission_code(db, tenant_id=, membership_id=, membership_role=, permission_code=)` — plain function |
| Router | `api/v1/access.py` (prefix `/access`): permissions, roles, members, invitations, teams, login history | `api/v1/rbac.py`: 16 routes under `/rbac` |
| Seeding | `backend/scripts/seed_permissions.py` (7 `access.*` / `teams.*` codes) | none |
| Callers | none in `api/v1` | none in `api/v1` |

They share nothing but `tenants` and `tenant_memberships`. The membership-role string (`owner`, `admin`, `member`, …
in `tenant_memberships.role`) remains the only thing routers actually consult.

---

## 6. Architecture and flow

```text
Request ──► get_current_user (JWT) ──► get_tenant_context (X-Tenant-ID, active membership)
                                               │ TenantContext(tenant, membership_role, user, membership)
                                               ▼
                           api/v1/rbac.py handler
                           ├─ require_rbac_admin(context)        role in {owner, admin, superuser}
                           ├─ require_platform_admin(context)    user.is_superuser   (catalog writes)
                           ├─ require_role_editable(context, r)  system role ⇒ platform admin only
                           ├─ tenant-scoped SELECT / INSERT / DELETE on rbac_* tables
                           └─ RbacHistory row in the same transaction (role, grant, membership events)

Evaluation (available, not yet called by module routers):
  core/rbac.py: effective_permission_codes(db, tenant_id, membership_id)
    rbac_permissions ⋈ rbac_role_permissions ⋈ rbac_roles ⋈ rbac_membership_roles
    WHERE membership_roles.tenant_id = T AND membership_id = M AND roles.tenant_id = T
      AND role_permissions.tenant_id = T AND roles.active AND permissions.active
    → set[str] of permission_code (scope columns selected but discarded)
  require_permission_code(...) → 403 "Missing permission: <code>" unless owner/superuser or code ∈ set
```

---

## 7. Data model summary

Seven tables, all UUID primary keys, all with `created_at` / `updated_at` from `TimestampMixin`. Six carry
`tenant_id → tenants.id ON DELETE CASCADE` with an index; `rbac_permissions` is global. Full column tables,
constraint and index names are in [DATABASE.md](DATABASE.md).

---

## 8. API summary

Base `/api/v1`, headers `Authorization: Bearer` and `X-Tenant-ID`. Reads require tenant membership; the matrix and
all mutations require `require_rbac_admin`; permission creation additionally requires a platform administrator.
Routes (router order): `GET /rbac/matrix`, `GET|POST /rbac/permissions`, `GET|POST /rbac/roles`, `GET|PATCH /rbac/roles/{role_id}`,
`GET|POST /rbac/permission-sets`, `GET|POST /rbac/roles/{role_id}/permissions`, `DELETE /rbac/roles/{role_id}/permissions/{grant_id}`,
`GET|POST /rbac/memberships/{membership_id}/roles`, `GET /rbac/effective-permissions`, `GET /rbac/history`. See [API.md](API.md).

---

## 9. Frontend summary

Sidebar group Users & Access → Roles (`#rbac`) and Permissions Matrix (`#rbac/permissions`); pattern route
`#rbac/<id>`. `RbacDashboardPage` (wired: stat cards + searchable roles table) and `RbacRoleDetailsPage` (wired:
role header, details, grants table) are read-only. `PermissionsMatrixPage` renders `PendingScreen`. The API client
exposes six GET wrappers and no mutations. See [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-rule compliance

| Rule | As built | Gap |
|---|---|---|
| 3 Tenant isolation | Every `rbac_*` query in the router and in `core/rbac.py` filters on `context.tenant.id`; membership and role existence are checked inside the tenant before linking; cross-tenant IDs yield 404/400. | `rbac_permissions` is intentionally global. |
| 4 Audit sensitive mutations | Role create/update/deactivate, grant, revoke and membership-role assignment write `rbac_history` in the same transaction. | Permission create, permission-set create, and any future deactivation of permissions are not recorded; `MEMBERSHIP_ROLE_ASSIGNED` lacks actor and `event_at`; no central audit service exists (`backend/app/audit/*` are placeholders). |
| 7 Migrations | `0047_enterprise_rbac.py` creates all seven tables. | One model index missing from the migration (see DATABASE.md). |
| 10 Maker-checker | Not applicable to this batch's own flows. | RBAC is the mechanism maker-checker roles will need; until routers adopt `require_permission_code`, reviewer/approver separation cannot be expressed (root `SECURITY.md`, "Known gaps"). |
| 1, 2, 5, 6, 8, 9 | Not applicable (no form logic, statutory rules, AI data, evidence or MCA integration). | — |

---

## 11. Non-functional requirements

- Evaluation must stay a single joined query per request (`effective_permission_codes` is one `SELECT`); routers adopting it should call it once per request, not per row.
- `GET /rbac/history` is capped at 500 rows, newest first; list endpoints are otherwise unpaginated (`docs/audits/pr057-performance-query-hardening.md` flags the module for missing pagination markers).
- Matrix endpoint performs four queries regardless of tenant size (asserted by `test_matrix_returns_roles_with_counts_in_four_queries`).
- All timestamps are `timestamptz`; history `event_at` is set with `datetime.now(timezone.utc)` where set at all.

---

## 12. Risks and open questions

1. Two parallel role models with no bridge: which one is authoritative for a membership, and when is PR-004's `role_id` retired?
2. `admin` is not in the `require_permission_code` bypass set but is in every `require_admin` set; adopting the evaluator without seeding and assigning roles would lock tenant admins out of mutations.
3. Scope metadata (`scope_type`, `scope_reference`, `conditions_json`) has no defined grammar; evaluation semantics for entity- or module-scoped grants are undecided.
4. Free-text `event_type` / `subject_type` in `rbac_history`; no immutability guarantee (ordinary table with `updated_at`).
5. `GET /rbac/permissions` and `GET /rbac/history` are readable by any tenant member; whether non-admin members should see the catalog, grants and history is an open product decision.

---

## 13. Definition of done

- [x] Seven `rbac_*` models, schemas, migration and router exist and are registered (static check).
- [ ] `rbac_permissions` seeded with the agreed catalog through a committed script.
- [ ] At least one module router enforces a mutation with `require_permission_code`, with tests proving a member without the grant gets 403 and a member with it succeeds.
- [ ] Membership-role revoke, permission-set item endpoints, and history for every mutation.
- [ ] Permissions Matrix page wired to `GET /rbac/matrix` with grant/revoke actions.
- [ ] API tests through `TestClient` covering tenant isolation and the authorization matrix in [SECURITY.md](SECURITY.md).
- [ ] [ACCEPTANCE.md](ACCEPTANCE.md) signed off.
