# PR-004-users-access — CHECKLIST.md

## 1. Purpose

This is the implementation checklist for PR-004 Users & Access. A box is ticked only where the item was confirmed by opening the source file during the static review. Items that need a command to run, a running system or a human decision are left open.

---

## 2. Database and migration

- [x] `backend/migrations/versions/0004_users_access.py` exists with `revision = "0004_users_access"` and `down_revision = "0003_multitenancy"`.
- [x] `permissions` table with `uq_permissions_code` and `ix_permissions_code`.
- [x] `roles` table with `tenant_id` FK (CASCADE), `uq_roles_tenant_name`, `ix_roles_tenant_id`.
- [x] `role_permissions` table with `uq_role_permissions_role_permission`.
- [x] `invitations` table with `tenant_id` FK (CASCADE), `role_id` FK (SET NULL), `ix_invitations_tenant_id`.
- [x] `teams` table with `uq_teams_tenant_name`, `ix_teams_tenant_id`.
- [x] `team_members` table with `uq_team_members_team_membership`.
- [x] `tenant_memberships.role_id` with `fk_tenant_memberships_role_id_roles` (SET NULL) and `ix_tenant_memberships_role_id`.
- [x] `downgrade()` of `0004_users_access` drops every object its upgrade creates.
- [x] `backend/migrations/versions/0052_access_team_fields.py` exists with `down_revision = "0051_release_acceptance"`, adds `teams.manager_membership_id` (FK SET NULL, indexed) and `teams.is_active` (server default `true`), and indexes `team_members.team_id` and `team_members.membership_id`; its `downgrade()` reverses each step.
- [x] `0053_mockscreen_merge.py` lists `0052_access_team_fields` among its `down_revision` tuple.
- [ ] Check constraint on `invitations.status`.
- [ ] Unique pending invitation per (`tenant_id`, `email`).
- [ ] Unique, indexed `invitations.token_hash`.
- [ ] `tenant_id` on `team_members`; indexes on `role_permissions.permission_id` and `invitations.role_id`.
- [ ] Inviter and acceptance columns on `invitations`.
- [ ] `alembic upgrade head` run on a clean database.
- [ ] Downgrade through `0052_access_team_fields` and `0004_users_access` run on a test database.

---

## 3. Backend models and schemas

- [x] `Role`, `Permission`, `RolePermission`, `Invitation`, `Team`, `TeamMember` models exist, one file each.
- [x] `Team` declares `manager_membership_id` and `is_active`.
- [x] `TenantMembership.role_id` and relationship `assigned_role` exist.
- [x] All six models are imported in `backend/app/models/__init__.py`.
- [x] `backend/app/schemas/access.py` defines `PermissionRead`, `RoleCreate`, `RoleRead`, `InvitationCreate`, `InvitationRead`, `TeamRef`, `MemberRead`, `MemberUpdate`, `TeamCreate`, `TeamUpdate`, `TeamMemberAdd`, `TeamMemberRead`, `TeamRead`, `LoginHistoryRead`.
- [ ] Schemas for role update and invitation acceptance.
- [ ] `team_members` indexes declared on the `TeamMember` model to match the migration.

---

## 4. Backend API

- [x] `access_router` is included in `backend/app/api/router.py` under the API prefix.
- [x] `GET /access/permissions` (`list_permissions`).
- [x] `GET /access/roles` (`list_roles`) — tenant-filtered, permission codes in one query.
- [x] `POST /access/roles` (`create_role`) — rejects unknown permission codes with 400.
- [x] `GET /access/members` (`list_members`) — tenant-filtered, includes inactive memberships, teams and last sign-in.
- [x] `PATCH /access/members/{membership_id}` (`update_member`) — tenant-scoped lookup, role validation.
- [x] `GET /access/invitations` (`list_invitations`) — tenant-filtered, status filter, capped at 500.
- [x] `POST /access/invitations` (`create_invitation`) — stores token hash, `pending`, expiry from `expires_in_days`.
- [x] `POST /access/invitations/{invitation_id}/revoke` (`revoke_invitation`) — pending only, clears the hash.
- [x] Team routes `GET` / `POST /access/teams`, `PATCH` / `DELETE /access/teams/{team_id}`, `POST /access/teams/{team_id}/members`, `DELETE /access/teams/{team_id}/members/{membership_id}` — tenant-scoped, membership references validated.
- [x] `GET /access/login-history` (`list_login_history`) — tenant members only, status / date / user filters, `limit` 1–500.
- [x] Every handler calls `_require_access_admin`.
- [ ] Duplicate role name returns 409.
- [ ] Role update and delete; `is_system` protection.
- [ ] Clearing a member's role.
- [ ] Membership role-string change and ownership transfer.
- [ ] Invitation delivery, accept, resend, expiry handling, duplicate checks.
- [ ] Pagination and search on member, role and team lists.
- [ ] Service / repository layer for access logic.

---

## 5. Authorization and security

- [x] `backend/app/core/permissions.py` defines `require_permission(permission_code)`.
- [x] `require_permission` evaluates only the caller's own membership role and filters by tenant.
- [x] Owner-protection rule in `update_member` (admin cannot modify an owner membership).
- [x] Self-deactivation rule in `update_member`.
- [x] Deactivated memberships are excluded by `repositories/tenants.py:get_membership`.
- [x] Invitation token is stored only as a SHA-256 hash; `InvitationRead` has no `token_hash`.
- [x] `list_login_history` does not select `refresh_token_hash`.
- [x] `backend/scripts/seed_permissions.py` defines seven permission codes and upserts them.
- [ ] `require_permission` attached to the access routes.
- [ ] Default system roles seeded per tenant and granted the codes.
- [ ] Seeder included in the deployment sequence.
- [ ] Last-active-owner guard.
- [ ] Self-role-change guard.
- [ ] Login history limited to activity in the caller's tenant (decision required).
- [ ] Refresh sessions revoked or re-checked on deactivation (decision required).
- [ ] Superuser actions on tenant access are restricted or audited (decision required).

---

## 6. Audit

- [x] `_audit()` in `access.py` writes `security_audit_events` with category `ACCESS` and the caller as actor.
- [x] Audit event on member update (when values change), invitation create and revoke.
- [x] Audit event on team create, update, delete, member add and member remove.
- [ ] Audit record on role create / change / delete.
- [ ] Audit of refused attempts on owner memberships.
- [ ] Audit records immutable (append-only store, PR-048).

---

## 7. Frontend

- [x] `frontend/src/api/access.ts` defines `listMembers`, `listRoles`, `inviteUser`, `listInvitations`, `revokeInvitation`, `updateMember`, `listTeams`, `createTeam`, `updateTeam`, `deleteTeam`, `addTeamMember`, `removeTeamMember`, `listLoginHistory`.
- [x] `#users-access` is routed to `UsersAccessPage` in `frontend/src/App.tsx`.
- [x] `UsersAccessPage` is wired to the API with Users, Invite User and Roles tabs.
- [x] `#users-access/invite` and `#users-access/teams` are routed (to `PendingScreen` placeholders).
- [x] Sidebar group **Users & Access** exists in `frontend/src/app/navigation.ts`.
- [ ] Users screen rebuilt on shared `ui` primitives per `23.6 users.png`, showing teams and last sign-in.
- [ ] Invite Users screen implemented per `23.1 invite-users.png`, with invitation list and revoke.
- [ ] Teams screen implemented per `23.5 teams.png` on the existing client functions.
- [ ] Login History screen wired to `listLoginHistory` (with PR-048).
- [ ] Role creation / editing available in the UI (one role model).
- [ ] Mutation error and success feedback; confirmation on deactivation.
- [ ] Tenant-keyed data loading with `useTenantQuery`.
- [ ] Mis-encoded fallback literal in the Roles tab fixed.
- [ ] Permission-aware visibility of administration controls.

---

## 8. Tests

- [x] `backend/tests/test_access_models.py` exists with three model tests.
- [x] `backend/tests/test_access_roles_listing.py` exists with four `list_roles` tests.
- [x] `backend/tests/test_access_teams.py` exists with eighteen test functions for teams, members listing and invitations.
- [x] `backend/tests/test_access_login_history.py` exists with six login-history tests.
- [x] `backend/tests/test_security_hardening.py` contains three `require_permission` tests and the owner-protection test.
- [ ] API tests for all fifteen endpoints through the HTTP layer.
- [ ] Two-tenant isolation tests for access against a real database.
- [ ] Database constraint and cascade tests.
- [ ] Frontend component tests for `UsersAccessPage`.
- [ ] End-to-end invitation and deactivation flow.
- [ ] `python -m pytest -q` run and recorded.
- [ ] `npx tsc --noEmit`, `npm run build`, `npm run test` run and recorded.

---

## 9. Documentation and decisions

- [x] Twelve standard documents present in `specs/PR-004-users-access/`.
- [x] Relation to PR-047 enterprise RBAC documented.
- [ ] PR-004 / PR-047 role-model decision made and recorded.
- [ ] Login-history ownership (PR-004 / PR-048) decided.
- [ ] Manual smoke script in [TESTING.md](TESTING.md) performed and evidence captured.
- [ ] Acceptance sign-off recorded in [ACCEPTANCE.md](ACCEPTANCE.md).

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
