# PR-004-users-access — README.md

## Overview

**PR-004 — Users & Access** is the tenant-scoped user-administration batch of PracROC. It adds roles, a permission catalogue, role-to-permission mapping, role assignment on tenant memberships, membership activation and deactivation, invitations and teams.

PR-002 answers *who is calling*. PR-003 answers *which organisation the call is for*. PR-004 answers *what the caller may do inside that organisation*.

The batch is partly built. The tables, fifteen administration endpoints (roles, members, invitations, teams and login history) and one wired screen exist, and member, invitation and team changes are written to the security audit table. Invitation acceptance, role editing, permission-based enforcement on routes and the Invite Users, Teams and Login History screens do not. This folder states the target and records, file by file, what the working tree contained on 2026-10-03.

---

## Specification ID

```text
PR-004
```

Module code used in requirement IDs: `UAC` (Users & Access Control).

---

## Status

| Area | Status | Evidence |
|---|---|---|
| Role, permission and role-permission tables | Built | `backend/app/models/role.py`, `permission.py`, `role_permission.py`, `backend/migrations/versions/0004_users_access.py` |
| Role assignment on a membership (`tenant_memberships.role_id`) | Built | `backend/app/models/tenant_membership.py`; `update_member` in `backend/app/api/v1/access.py` |
| Membership activation / deactivation | Built | `update_member`; enforcement in `backend/app/repositories/tenants.py:get_membership` |
| Owner protection and self-deactivation guard | Built | `update_member`; `test_admin_cannot_modify_owner_membership` in `backend/tests/test_security_hardening.py` |
| Role API | Partial | list and create only; no update, delete or permission editing |
| Permission catalogue | Partial | read-only API; seven codes seeded by the manual script `backend/scripts/seed_permissions.py` |
| Permission dependency `require_permission(code)` | Partial | `backend/app/core/permissions.py` — defined and unit-tested, attached to no router |
| Invitations | Partial | create, list and revoke; the raw token is discarded; no delivery, accept, resend or expiry processing |
| Teams | Partial | API built: CRUD and membership routes in `access.py`; manager and active flag from `backend/migrations/versions/0052_access_team_fields.py`; `TeamsPage.tsx` is a placeholder |
| Login history | Partial | API built: `GET /api/v1/access/login-history`; the PR-048 screen `#security/login-history` is a placeholder |
| User account lifecycle (create or deactivate a user) | Planned | no endpoint; user rows are created by `backend/scripts/create_admin.py` only |
| Users & Access screen | Partial | `frontend/src/pages/settings/UsersAccessPage.tsx` — wired, three tabs, not on the shared design primitives |
| Invite Users screen | Planned | `frontend/src/pages/settings/InviteUsersPage.tsx` renders `PendingScreen` |
| Teams screen | Planned | `frontend/src/pages/settings/TeamsPage.tsx` renders `PendingScreen` |
| Audit of access changes | Partial | `_audit()` in `access.py` writes `security_audit_events` for member, invitation and team changes; role creation is not audited |
| Tests | Partial | `backend/tests/test_access_models.py`, `test_access_roles_listing.py`, `test_access_teams.py`, `test_access_login_history.py`, four tests in `test_security_hardening.py`; no frontend test |

---

## Scope

- Tenant-scoped roles with a unique name per tenant.
- A global permission catalogue of capability codes.
- Role-to-permission mapping.
- Role assignment to a tenant membership.
- Membership activation and deactivation with immediate loss of tenant access.
- Protection of owner memberships and of the caller's own membership.
- Invitations to join a tenant with a role, a hashed token and an expiry.
- Teams with an optional manager, an active flag and team membership inside a tenant.
- A server-side permission dependency for routers.
- Access administration API under `/api/v1/access`.
- Users, Invite Users and Teams screens under the **Users & Access** sidebar group.

---

## Out of Scope

- Login, tokens, sessions and password reset — [PR-002-authentication](../PR-002-authentication/README.md).
- Tenant creation, the `X-Tenant-ID` context and membership resolution — [PR-003-tenancy](../PR-003-tenancy/README.md).
- Scoped permissions, permission sets, multi-role memberships, delegated administration, SSO and organisation policies — [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md).
- The login-history screen, security events and the immutable audit trail — [PR-048-audit-security](../PR-048-audit-security/README.md). The access router nevertheless serves `GET /access/login-history` and writes `security_audit_events` rows; see Known Gaps.
- Client portal users — [PR-040-client-portal](../PR-040-client-portal/README.md).

---

## Dependencies

Upstream (this batch builds on):

| Batch | What PR-004 uses |
|---|---|
| [PR-001-foundation](../PR-001-foundation/README.md) | application factory, error envelope, request ID, database session |
| [PR-002-authentication](../PR-002-authentication/README.md) | `get_current_user`, the `users` and `auth_sessions` tables, `generate_opaque_token` / `hash_opaque_token` |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `tenants`, `tenant_memberships`, `get_tenant_context`, `TenantContext` |
| [PR-048-audit-security](../PR-048-audit-security/README.md) | the `security_audit_events` table written by `_audit()` |

Downstream (batches that rely on this one):

| Batch | Reliance |
|---|---|
| PR-005 onwards (every tenant module) | the membership role string resolved by PR-003 and administered here gates mutations (the `require_admin` pattern) |
| [PR-016-workflow-tasks](../PR-016-workflow-tasks/README.md) | assignees, reviewers and approvers are tenant members; teams are the intended workload unit |
| [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md) | adds a second, richer role model keyed on `tenant_memberships.id` |
| [PR-048-audit-security](../PR-048-audit-security/README.md) | owns the audit trail and the login-history screen this batch feeds |

### Relation to PR-047 enterprise RBAC

Three authorization mechanisms exist in the working tree. Only the first is enforced on the access routes.

| # | Mechanism | Introduced by | State |
|---|---|---|---|
| 1 | Role string `tenant_memberships.role` (`owner`, `admin`, `member`) checked by per-router guards | PR-003 | Enforced, including by `_require_access_admin` in this batch |
| 2 | `roles` + `permissions` + `role_permissions` + `tenant_memberships.role_id`, checked by `core/permissions.py:require_permission` | PR-004 | Stored and administrable; the dependency is attached to no route |
| 3 | `rbac_roles`, `rbac_permissions`, `rbac_role_permissions`, `rbac_permission_sets`, `rbac_permission_set_items`, `rbac_membership_roles`, `rbac_history`, checked by `core/rbac.py:require_permission_code` | PR-047 | Separate tables and API (`/api/v1/rbac/*`); `require_permission_code` is called by no route |

PR-047 does not extend the PR-004 tables; it adds parallel ones. The sidebar entries **Roles** (`#rbac`) and **Permissions Matrix** (`#rbac/permissions`) under Users & Access open PR-047 pages, while the **Roles** tab inside `#users-access` lists PR-004 roles. A role created in one model is not visible in the other. Consolidating the two models is an open decision recorded in [SPEC.md](SPEC.md) section 12.

---

## As-Built Implementation Map

| Layer | Path |
|---|---|
| Models | `backend/app/models/role.py`, `permission.py`, `role_permission.py`, `invitation.py`, `team.py`, `team_member.py`, `tenant_membership.py` (adds `role_id`) |
| Model registry | `backend/app/models/__init__.py` |
| Migrations | `backend/migrations/versions/0004_users_access.py`; `backend/migrations/versions/0052_access_team_fields.py` (team manager, active flag, `team_members` indexes) |
| Schemas | `backend/app/schemas/access.py`; shared `Email` type in `backend/app/schemas/common.py` |
| Router | `backend/app/api/v1/access.py`, registered in `backend/app/api/router.py` |
| Permission dependency | `backend/app/core/permissions.py` |
| Audit table written | `backend/app/models/security_audit_event.py` (PR-048) |
| Seed script | `backend/scripts/seed_permissions.py` |
| Frontend pages | `frontend/src/pages/settings/UsersAccessPage.tsx` (wired); `InviteUsersPage.tsx` and `TeamsPage.tsx` (`PendingScreen`) |
| Frontend API client | `frontend/src/api/access.ts` |
| Routes and sidebar | `frontend/src/App.tsx` (`staticRoutes`), `frontend/src/app/navigation.ts` |
| Tests | `backend/tests/test_access_models.py`, `test_access_roles_listing.py`, `test_access_teams.py`, `test_access_login_history.py`, `access_slice_fakes.py` (helper), `test_security_hardening.py` |
| Generator script | `scripts/PR004.ps1` (historical record; later commits rewrote `core/permissions.py`, `access.py`, `schemas/access.py`, `team.py`, `api/access.ts` and `App.tsx`, and `frontend/src/pages/HomePage.tsx` no longer exists) |

---

## Known Gaps

1. **No way to add a second member to a tenant through the API.** `create_invitation` hashes a token and discards the raw value; no endpoint accepts an invitation and no endpoint creates a membership. Root `SECURITY.md` lists invitation acceptance as not implemented.
2. **Permissions are not enforced.** `require_permission` is attached to no route; the seven seeded `access.*` / `teams.*` codes gate nothing. Every access endpoint uses the role-string guard `_require_access_admin`.
3. **Roles cannot be edited or deleted**, and a membership's role cannot be cleared once set (`role_id: null` is read as "not supplied").
4. **The legacy role string cannot be changed through the API.** No endpoint promotes a member to `admin` or transfers ownership, and there is no last-owner guard.
5. **Teams have no screen.** The API exists but `TeamsPage` is a placeholder. `team_members` has no `tenant_id`, so only application code prevents a cross-tenant team link.
6. **Audit is partial.** Role creation and refused attempts are not recorded; events are written by a local helper into a table without immutability protection.
7. **No user account administration.** No endpoint changes `users.is_active`; only the membership flag is managed.
8. **Invitation hygiene is incomplete**: no delivery, resend or expiry processing (status never becomes `expired`); duplicates and invitations to existing members are accepted; `status` is free text and only `pending` and `revoked` are written.
9. **Duplicate role names are not handled**: the unique-constraint violation is not caught in `create_role` (team names are handled with 409).
10. **Lists are unpaginated**: members, roles and teams are unbounded; invitations are capped at 500 and login history at 500. An earlier PR-057 audit report flagged `access.py` for `UNBOUNDED_QUERY` and `PAGINATION`; the report regenerated 2026-10-03T11:31:20Z lists it only for low `JOIN_COMPLEXITY` and `QUERY_EXECUTION`, because the caps satisfy its `.limit(` marker, not because members, roles or teams are paginated.
11. **Frontend drift from the design system**: `UsersAccessPage` uses raw antd inside a `<main>` with inline styles, has no error handling on mutations, no role creation, ignores the teams and last sign-in returned by the API, and renders a mis-encoded dash literal for roles without permissions. Nine of the thirteen client functions in `api/access.ts` are used by no page. Other screens resolve user names through `GET /access/member-directory` (names and active flag only, readable by every member); `GET /access/members` stays with access admins.
12. **Two disjoint role models** (PR-004 and PR-047) are reachable from the same sidebar group.
13. **Login history overlaps PR-048 and is not tenant-specific**: sessions carry no tenant, so an administrator sees a member's sessions from every tenant.

---

## Mock Screens

Images live in `specs/mockscreens/23-users-access/`; prompts in `specs/mockscreens/prompts/23-users-access/`.

| Screen | Image | Prompt | Served by |
|---|---|---|---|
| Users | `23.6 users.png` | [users.md](../mockscreens/prompts/23-users-access/users.md) | PR-004 — `#users-access` (partial) |
| Invite Users | `23.1 invite-users.png` | [invite-users.md](../mockscreens/prompts/23-users-access/invite-users.md) | PR-004 — `#users-access/invite` (placeholder) |
| Teams | `23.5 teams.png` | [teams.md](../mockscreens/prompts/23-users-access/teams.md) | PR-004 — `#users-access/teams` (placeholder; API built) |
| Roles | `23.4 roles.png` | [roles.md](../mockscreens/prompts/23-users-access/roles.md) | PR-047 — `#rbac`; PR-004 shows a read-only Roles tab |
| Permissions Matrix | `23.3 permissions-matrix.png` | [permissions-matrix.md](../mockscreens/prompts/23-users-access/permissions-matrix.md) | PR-047 — `#rbac/permissions` (placeholder) |
| Login History | `23.2 login-history.png` | [login-history.md](../mockscreens/prompts/23-users-access/login-history.md) | PR-048 — `#security/login-history` (placeholder; API in this batch's router) |

---

## Document Index

| File | Content |
|---|---|
| [README.md](README.md) | Overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Domain model, business rules, architecture, platform-rule compliance |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-UAC-*` requirements with Built / Partial / Planned status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria and sign-off table |
| [API.md](API.md) | The fifteen `/api/v1/access` endpoints as declared, audit events, plus planned endpoints |
| [DATABASE.md](DATABASE.md) | Tables, columns, constraints, indexes and integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Hash routes, sidebar entries, screens and gaps against the mock screens |
| [BACKEND.md](BACKEND.md) | Models, schemas, handlers, audit helper, permission dependency, seed script |
| [SECURITY.md](SECURITY.md) | Authorization matrix, tenant isolation, invitation tokens, threats |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps, required tests, commands |
| [MIGRATION.md](MIGRATION.md) | Revisions `0004_users_access` and `0052_access_team_fields`: upgrade, downgrade, safety notes |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist ticked from static review only |

---

## Related Documentation

- Root [SECURITY.md](../../SECURITY.md) — authorization and tenant-isolation behaviour and known gaps.
- Root [DESIGN.md](../../DESIGN.md) — design system and the archetype mapping for the `23-users-access` screens.
- [docs/security/authorization.md](../../docs/security/authorization.md) and [docs/security/security-model.md](../../docs/security/security-model.md).
- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md) and [docs/database/tenancy.md](../../docs/database/tenancy.md).
- [docs/security/audit-logging.md](../../docs/security/audit-logging.md).
- [docs/product/personas.md](../../docs/product/personas.md).
