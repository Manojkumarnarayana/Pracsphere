# PR-004-users-access — DATABASE.md

## 1. Purpose

This document describes the schema owned by PR-004 as defined in the SQLAlchemy models (`backend/app/models/`) and two Alembic revisions read on 2026-10-03: `backend/migrations/versions/0004_users_access.py` (the batch's own schema) and `backend/migrations/versions/0052_access_team_fields.py` (later columns and indexes on the team tables). No migration was applied during this review.

---

## 2. Table list

| Table | Model | Tenant-owned | Purpose |
|---|---|---|---|
| `permissions` | `Permission` (`permission.py`) | No — global catalogue | Capability codes |
| `roles` | `Role` (`role.py`) | Yes | Tenant roles |
| `role_permissions` | `RolePermission` (`role_permission.py`) | Via `roles` | Role-to-permission link |
| `invitations` | `Invitation` (`invitation.py`) | Yes | Offers to join a tenant |
| `teams` | `Team` (`team.py`) | Yes | Tenant teams |
| `team_members` | `TeamMember` (`team_member.py`) | Via `teams` | Team-to-membership link |
| `tenant_memberships` (altered) | `TenantMembership` (`tenant_membership.py`) | Yes | Gains `role_id` |

The access router also writes rows to `security_audit_events` (model `SecurityAuditEvent`, created by `0048_audit_security.py`, owned by PR-048). That table is not part of this batch's schema; see section 11.

All primary keys are `UUID` generated in Python (`default=uuid.uuid4`); the migrations define no server-side default for `id`. `created_at` / `updated_at` come from `TimestampMixin` (`backend/app/models/base.py`) with Python-side `datetime.utcnow` defaults and no server default.

---

## 3. permissions

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | primary key |
| `code` | String(120) | No | capability code, e.g. `access.members.manage` |
| `description` | String(500) | Yes | |

- Unique constraint `uq_permissions_code` on `code`.
- Index `ix_permissions_code` on `code` (created as a plain index by the migration).
- No timestamps, no `tenant_id`, no active flag.
- Model and migration differ in form: the model declares `unique=True, index=True` on `code`, the migration creates a separate unique constraint plus a non-unique index. Uniqueness is enforced either way.

---

## 4. roles

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | primary key |
| `tenant_id` | UUID | No | FK → `tenants.id`, `ondelete=CASCADE` |
| `name` | String(120) | No | |
| `description` | String(500) | Yes | |
| `is_system` | Boolean | No | server default `false`; never set or read by the API |
| `created_at` | DateTime(timezone) | No | |
| `updated_at` | DateTime(timezone) | No | |

- Unique constraint `uq_roles_tenant_name` on (`tenant_id`, `name`).
- Index `ix_roles_tenant_id` on `tenant_id`.
- ORM relationship `permission_links` → `RolePermission` with `cascade="all, delete-orphan"`.

---

## 5. role_permissions

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | primary key |
| `role_id` | UUID | No | FK → `roles.id`, `ondelete=CASCADE` |
| `permission_id` | UUID | No | FK → `permissions.id`, `ondelete=CASCADE` |

- Unique constraint `uq_role_permissions_role_permission` on (`role_id`, `permission_id`).
- No separate index on `permission_id`; no timestamps; no `tenant_id` (tenant is that of the role).

---

## 6. invitations

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | primary key |
| `tenant_id` | UUID | No | FK → `tenants.id`, `ondelete=CASCADE` |
| `email` | String(320) | No | stored lower-cased by the router |
| `role_id` | UUID | Yes | FK → `roles.id`, `ondelete=SET NULL` |
| `token_hash` | String(128) | Yes | SHA-256 hex digest of the invitation token; unique; set to null on revoke and on accept |
| `status` | String(40) | No | server default `pending` |
| `expires_at` | DateTime(timezone) | Yes | router sets creation time + `expires_in_days` (1–30, default 7) |
| `invited_by_user_id` | UUID | Yes | FK → `users.id`, `ondelete=SET NULL`; the admin who created it (`0057_invitation_acceptance`) |
| `accepted_at` | DateTime(timezone) | Yes | set when the link is redeemed (`0057`) |
| `accepted_user_id` | UUID | Yes | FK → `users.id`, `ondelete=SET NULL`; the user who redeemed it (`0057`) |
| `created_at` | DateTime(timezone) | No | |
| `updated_at` | DateTime(timezone) | No | |

- Index `ix_invitations_tenant_id` on `tenant_id`.
- Unique index `ix_invitations_token_hash` on `token_hash` (`0057_invitation_acceptance`): the public accept endpoint looks invitations up by hash, and one link can resolve to only one invitation. Null hashes (revoked, accepted) do not collide.
- No unique constraint on (`tenant_id`, `email`); no index on `email` or `role_id`.

---

## 7. teams and team_members

`teams`:

| Column | Type | Null | Default / Notes | Added by |
|---|---|---|---|---|
| `id` | UUID | No | primary key | `0004` |
| `tenant_id` | UUID | No | FK → `tenants.id`, `ondelete=CASCADE` | `0004` |
| `name` | String(160) | No | | `0004` |
| `description` | String(500) | Yes | | `0004` |
| `created_at` | DateTime(timezone) | No | | `0004` |
| `updated_at` | DateTime(timezone) | No | | `0004` |
| `manager_membership_id` | UUID | Yes | FK `fk_teams_manager_membership_id_tenant_memberships` → `tenant_memberships.id`, `ondelete=SET NULL`; index `ix_teams_manager_membership_id` | `0052_access_team_fields` |
| `is_active` | Boolean | No | server default `true` | `0052_access_team_fields` |

- Unique constraint `uq_teams_tenant_name` on (`tenant_id`, `name`). Index `ix_teams_tenant_id`.
- ORM relationship `members` → `TeamMember` with `cascade="all, delete-orphan"`.
- The manager is a membership; it does not have to be a team member (comment in `team.py`).

`team_members`:

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | primary key |
| `team_id` | UUID | No | FK → `teams.id`, `ondelete=CASCADE` |
| `membership_id` | UUID | No | FK → `tenant_memberships.id`, `ondelete=CASCADE` |

- Unique constraint `uq_team_members_team_membership` on (`team_id`, `membership_id`).
- Indexes `ix_team_members_team_id` and `ix_team_members_membership_id`, created by `0052_access_team_fields`. The `TeamMember` model does not declare them (`index=True` is absent), so model metadata and migrated schema differ here.
- No `tenant_id`, no timestamps, no team role column (the manager is held on `teams`).

The access router reads and writes both tables (see [BACKEND.md](BACKEND.md)).

---

## 8. tenant_memberships (altered)

Column added by this batch:

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `role_id` | UUID | Yes | FK `fk_tenant_memberships_role_id_roles` → `roles.id`, `ondelete=SET NULL`; index `ix_tenant_memberships_role_id` |

Existing columns from PR-003 (`0003_multitenancy.py`): `id`, `tenant_id`, `user_id`, `role` (String(50), server default `member`), `is_active` (server default `true`), `created_at`, `updated_at`; unique `uq_tenant_memberships_tenant_user`. The role string `role` and the role reference `role_id` coexist: guards read `role`, the Users screen edits `role_id`.

---

## 9. Keys, constraints and status values

Foreign keys:

| Child column | Parent | `ondelete` | Constraint name in the migration |
|---|---|---|---|
| `roles.tenant_id` | `tenants.id` | CASCADE | not named in the migration |
| `role_permissions.role_id` | `roles.id` | CASCADE | not named |
| `role_permissions.permission_id` | `permissions.id` | CASCADE | not named |
| `invitations.tenant_id` | `tenants.id` | CASCADE | not named |
| `invitations.role_id` | `roles.id` | SET NULL | not named |
| `invitations.invited_by_user_id` | `users.id` | SET NULL | `fk_invitations_invited_by_user_id_users` |
| `invitations.accepted_user_id` | `users.id` | SET NULL | `fk_invitations_accepted_user_id_users` |
| `teams.tenant_id` | `tenants.id` | CASCADE | not named |
| `teams.manager_membership_id` | `tenant_memberships.id` | SET NULL | `fk_teams_manager_membership_id_tenant_memberships` |
| `tenant_memberships.role_id` | `roles.id` | SET NULL | `fk_tenant_memberships_role_id_roles` |
| `team_members.team_id` | `teams.id` | CASCADE | not named |
| `team_members.membership_id` | `tenant_memberships.id` | CASCADE | not named |

Status and enum values:

| Column | Values | Enforcement |
|---|---|---|
| `invitations.status` | `pending` (on create), `revoked` (on revoke) and `accepted` (on accept) are written; `expired` is never written (expiry is evaluated from `expires_at`) | free text; no check constraint |
| `tenant_memberships.role` | `owner`, `admin`, `member` | free text; no check constraint |
| `roles.is_system` | `true` / `false` | boolean; always `false` in practice |
| `teams.is_active` | `true` / `false` | boolean; settable through the team API |

---

## 10. Tenant isolation

- `roles`, `invitations` and `teams` carry `tenant_id` (NOT NULL, indexed, cascading from `tenants`).
- `permissions` is deliberately global: one catalogue for the whole platform.
- `role_permissions` and `team_members` have no `tenant_id`. The router scopes role reads by `Role.tenant_id` and team-link reads by a join to `teams` filtered on `Team.tenant_id`.
- The database does not enforce that `tenant_memberships.role_id`, `invitations.role_id`, `teams.manager_membership_id` or `team_members.membership_id` point to a row of the same tenant. The router checks all four through `_tenant_membership_ids` (memberships) and a tenant-filtered role lookup (roles); a direct database write is not checked.

The PR-055 database-integrity report (`docs/audits/pr055-database-integrity.md`, as committed at review time) lists for `0004_users_access.py`: `TENANT_SCOPE` (medium) on `permissions`, `role_permissions` and `team_members`, and `INDEX_COVERAGE` (low) on `role_permissions.role_id`, `role_permissions.permission_id` and `invitations.role_id`. The report predates `0052_access_team_fields` and is regenerated; read it before quoting.

---

## 11. History and audit tables

PR-004 has no `*_history` table of its own. Since the access router began calling `_audit()`, member updates, invitation create / revoke and every team change add a row to `security_audit_events` (`event_category = "ACCESS"`), with the details serialised into `metadata_json`. The dedicated `before_json` / `after_json` columns and the hash-chain columns (`previous_event_hash`, `event_hash`) of that table are left empty by this router. Role creation and role-permission links leave no trail other than `updated_at` on `roles`.

---

## 12. Integrity gaps

1. `invitations.status` and `tenant_memberships.role` are unconstrained strings.
2. No unique pending invitation per (`tenant_id`, `email`).
3. `team_members` and `role_permissions` lack `tenant_id` and cannot be tenant-checked without a join.
4. Cross-tenant references (`role_id`, `membership_id`, `manager_membership_id`) are not blocked by composite foreign keys.
5. Link tables have no timestamps or actor columns, so grants cannot be dated or attributed from the rows themselves.
6. Expired invitations keep `status = "pending"`; only `expires_at` shows they cannot be used.
7. Timestamps rely on Python defaults; rows inserted outside the ORM need explicit values.
8. `permissions` has no active flag or version, so retiring a code means deleting it, which cascades through `role_permissions`.
9. The `team_members` indexes exist only in the migration, not in the model.

---

## 13. Retention and immutability

- Deleting a tenant cascades to its roles, invitations, teams and memberships, and through them to `role_permissions` and `team_members`.
- Deleting a role nulls `tenant_memberships.role_id` and `invitations.role_id` and removes its `role_permissions` rows. No API deletes roles today.
- Deleting a membership nulls `teams.manager_membership_id` and removes its `team_members` rows.
- `DELETE /access/teams/{team_id}` hard-deletes the team and its links; the `TEAM_DELETED` audit event keeps the team name.
- Revoked invitations are kept with `status = revoked` and a null `token_hash`; nothing deletes invitations.
- Target: access-control changes are compliance-relevant and must be kept in an append-only audit trail (PR-048). `security_audit_events` has no database-level guard against update or delete, so immutability is not yet enforced.
