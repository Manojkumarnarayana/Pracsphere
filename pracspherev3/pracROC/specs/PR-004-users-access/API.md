# PR-004-users-access — API.md

## 1. Purpose

This document describes the access administration API as declared in `backend/app/api/v1/access.py` on 2026-10-03, then lists the endpoints the target specification still needs. Field names and types come from `backend/app/schemas/access.py`. No request was sent during this review.

---

## 2. Base path and headers

The router is declared as `APIRouter(prefix="/access", tags=["access"])` and included in `backend/app/api/router.py` with `settings.api_prefix` (`/api/v1`).

```text
Base path: /api/v1/access
```

| Header | Required | Notes |
|---|---|---|
| `Authorization: Bearer <access token>` | Yes | resolved by `get_current_user` in `backend/app/api/deps.py` |
| `X-Tenant-ID: <tenant uuid>` | Yes | resolved by `get_tenant_context` in `backend/app/core/tenancy.py` |
| `Content-Type: application/json` | On `POST` / `PATCH` with a body | |

Every handler depends on `get_tenant_context` and then calls `_require_access_admin(context)`, which allows `membership_role` in `{"owner", "admin", "superuser"}`. No route uses `require_permission` (`core/permissions.py`) or `require_permission_code` (`core/rbac.py`).

---

## 3. Endpoint summary

Routes are listed in router order. "Access admin" means the `_require_access_admin` role set above.

| Method | Path | Purpose | Authorization (as built) | Status |
|---|---|---|---|---|
| GET | `/api/v1/access/permissions` | List the global permission catalogue | access admin | Built |
| GET | `/api/v1/access/roles` | List the tenant's roles with permission codes | access admin | Built |
| POST | `/api/v1/access/roles` | Create a role | access admin | Built |
| GET | `/api/v1/access/members` | List the tenant's memberships, active and inactive, with teams and last sign-in | access admin | Built |
| GET | `/api/v1/access/member-directory` | Every member's `user_id`, `full_name` and `is_active` only, for owner / assignee names and pickers on other screens | any tenant member | Built |
| PATCH | `/api/v1/access/members/{membership_id}` | Assign a role and / or set the active flag | access admin; owner rows need owner or superuser | Built |
| GET | `/api/v1/access/invitations` | List the tenant's invitations, optionally by status | access admin | Built |
| POST | `/api/v1/access/invitations` | Create a pending invitation | access admin | Built |
| POST | `/api/v1/access/invitations/{invitation_id}/revoke` | Revoke a pending invitation | access admin | Built |
| GET | `/api/v1/access/teams` | List teams with manager and members | access admin | Built |
| POST | `/api/v1/access/teams` | Create a team, optionally with manager and members | access admin | Built |
| PATCH | `/api/v1/access/teams/{team_id}` | Edit name, description, manager or active flag | access admin | Built |
| DELETE | `/api/v1/access/teams/{team_id}` | Delete a team and its membership links | access admin | Built |
| POST | `/api/v1/access/teams/{team_id}/members` | Add a membership to a team | access admin | Built |
| DELETE | `/api/v1/access/teams/{team_id}/members/{membership_id}` | Remove a membership from a team | access admin | Built |
| GET | `/api/v1/access/login-history` | Sign-in sessions of the tenant's members | access admin | Built |

Fifteen routes in total. Invitation lookup and acceptance are public routes of the auth router (section 4A). The login-history route sits in this router although login history is PR-048 scope; the PR-048 screen `#security/login-history` does not call it (see [FRONTEND.md](FRONTEND.md)).

---

## 4. Endpoint detail

### 4.1 GET /access/permissions

- Handler: `list_permissions`. Response model: `list[PermissionRead]` (`id`, `code`, `description`).
- No query parameters. Ordered by `Permission.code`. The catalogue is global; the result is the same for every tenant.

### 4.2 GET /access/roles

- Handler: `list_roles`. Response model: `list[RoleRead]` (`id`, `name`, `description`, `permission_codes`).
- Filtered by `Role.tenant_id == context.tenant.id`, ordered by `Role.name`. Permission codes for all returned roles are loaded in one further query, ordered by code; that query is skipped when the tenant has no roles.
- `is_system`, `created_at` and `updated_at` are stored but not returned.

### 4.3 POST /access/roles

- Handler: `create_role`. Request: `RoleCreate`. Response model: `RoleRead`. Success status: 201.

| Request field | Type | Rules |
|---|---|---|
| `name` | string | required, 2–120 characters; stored after `strip()` |
| `description` | string or null | optional, at most 500 characters |
| `permission_codes` | list of string | optional, default `[]`; each code must exist in `permissions` |

| Status | When |
|---|---|
| 201 | role created; response echoes `permission_codes` from the request |
| 400 | `Unknown permissions: <codes>` — the transaction is rolled back |
| 422 | body fails schema validation |

A name that already exists in the tenant violates `uq_roles_tenant_name`. `create_role` does not catch `IntegrityError`, so the violation is not mapped to 409 (see section 6). The length rule is applied before `strip()`, so a name made only of whitespace passes validation. Role creation writes no audit event.

### 4.4 GET /access/members

- Handler: `list_members`. Response model: `list[MemberRead]`.
- No query parameters. Joins `tenant_memberships` to `users` and left-joins `roles`; filtered by tenant, ordered by `User.full_name`. Inactive memberships are included. Two further queries (skipped when there are no rows) load team names for all memberships, restricted to `Team.tenant_id`, and `max(auth_sessions.created_at)` per user.

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | membership id |
| `user_id` | UUID | |
| `email` | string | |
| `full_name` | string | |
| `role_id` | UUID or null | PR-004 role |
| `role_name` | string or null | role name when `role_id` is set; otherwise the membership role string |
| `is_active` | boolean | membership flag, not `users.is_active` |
| `membership_role` | string or null | `tenant_memberships.role` (`owner`, `admin`, `member`) |
| `joined_at` | datetime or null | `tenant_memberships.created_at` |
| `last_login_at` | datetime or null | latest `auth_sessions.created_at`; a session row is also written on refresh-token rotation, so this is the last token issue, not strictly the last password sign-in |
| `teams` | list of `TeamRef` (`id`, `name`) | ordered by team name |

### 4.5 PATCH /access/members/{membership_id}

- Handler: `update_member`. Path parameter `membership_id` (UUID). Request: `MemberUpdate`. Response model: `MemberRead`. Also depends on `get_current_user`.

| Request field | Type | Rules |
|---|---|---|
| `role_id` | UUID or null | optional; when a UUID is supplied the role must belong to the caller's tenant; `null` means "leave unchanged" |
| `is_active` | boolean or null | optional; `null` means "leave unchanged" |

| Status | `detail` | When |
|---|---|---|
| 200 | — | membership updated (or unchanged when both fields are omitted) |
| 404 | `Membership not found` | no membership with that id in the caller's tenant |
| 403 | `Only an owner can modify an owner membership` | target has role string `owner` and the caller is neither owner nor superuser |
| 400 | `You cannot deactivate your own active membership` | target is the caller and `is_active` is `false` |
| 400 | `Invalid role` | `role_id` is not a role of the caller's tenant |
| 422 | validation list | malformed UUID or body |

Checks run in the order shown. The handler changes `role_id` and `is_active` only; it never changes the role string. When the values changed, it writes a `MEMBER_UPDATED` audit event with the before and after values (section 5). The response is built without `joined_at`, `last_login_at` or `teams`, so those fields come back as `null` / `[]` from this route.

### 4.6 GET /access/invitations

- Handler: `list_invitations`. Response model: `list[InvitationRead]`.
- Query parameter `status` (optional string, compared after `lower()`; any value is accepted and an unknown one simply matches nothing).
- Filtered by tenant, ordered by `created_at` descending, at most 500 rows (`limit(500)`); `role_name` comes from a left join to `roles`.

| Response field | Type |
|---|---|
| `id` | UUID |
| `email` | string |
| `role_id` | UUID or null |
| `status` | string |
| `role_name` | string or null |
| `expires_at` | datetime or null |
| `created_at` | datetime or null |

`token_hash` is not part of `InvitationRead`.

### 4.7 POST /access/invitations

- Handler: `create_invitation`. Request: `InvitationCreate`. Response model: `InvitationCreated` (`InvitationRead` plus `accept_url` and `email_delivery`). Success status: 201.

| Request field | Type | Rules |
|---|---|---|
| `email` | string (`Email`) | required; trimmed, lower-cased, at most 320 characters, pattern `^[^@\s]+@[^@\s]+\.[^@\s]+$` |
| `role_id` | UUID or null | optional; must be a role of the caller's tenant |
| `expires_in_days` | integer | optional, default 7, between 1 and 30 |

| Status | When |
|---|---|
| 201 | invitation stored with `token_hash`, `status = "pending"`, `expires_at = now + expires_in_days`, `invited_by_user_id` = caller; audit event `INVITATION_CREATED` |
| 400 | `Invalid role` |
| 422 | body fails schema validation |

The raw token (`secrets.token_urlsafe(48)`) exists only in this request. Only its hash is stored. It is delivered two ways:

- `accept_url` in the response: `{FRONTEND_BASE_URL}/#accept-invitation?token=<raw token>`. It is returned only on create and never again (`InvitationRead` has no such field), so the inviting admin can share it directly. The token sits in the URL fragment, which browsers do not send to servers.
- An email through `app/core/mail.py` (`MAIL_PROVIDER`). `email_delivery` reports the outcome: `sent` (SMTP accepted it), `logged` (console provider, no mail server connected; the body, including the link, is logged only when `APP_ENV` is local), or `failed` (SMTP error, logged without the body). Delivery is best effort; the invitation is created in every case.

A lost link cannot be recovered: revoke the invitation and create a new one. Duplicate invitations and invitations for an existing member are accepted at create time; acceptance by an already active member returns 409.

### 4.8 POST /access/invitations/{invitation_id}/revoke

- Handler: `revoke_invitation`. No body. Response model: `InvitationRead` (`role_name` is not filled on this route).

| Status | `detail` | When |
|---|---|---|
| 200 | — | `status` set to `revoked`, `token_hash` set to null, audit event `INVITATION_REVOKED` |
| 404 | `Invitation not found` | no invitation with that id in the caller's tenant |
| 409 | `Only a pending invitation can be revoked` | `status` is not `pending` |

### 4.9 GET /access/teams

- Handler: `list_teams`. Response model: `list[TeamRead]`. Teams of the tenant ordered by name.
- `_team_reads` builds the response with two more queries for any number of teams: the `team_members` links (joined to `teams` and filtered by `Team.tenant_id`) and the tenant's memberships with users. A link whose membership is not in the tenant is dropped from the response.

| Field | Type | Notes |
|---|---|---|
| `id`, `name` | UUID, string | |
| `description` | string or null | |
| `is_active` | boolean | |
| `manager_membership_id` | UUID or null | null when the stored manager is not a membership of the tenant |
| `manager_user_id`, `manager_name` | UUID / string or null | from the manager's user |
| `members` | list of `TeamMemberRead` (`membership_id`, `user_id`, `full_name`, `email`, `is_active`) | ordered by full name |
| `created_at`, `updated_at` | datetime or null | |

### 4.10 POST /access/teams

- Handler: `create_team`. Request: `TeamCreate`. Response model: `TeamRead`. Success status: 201.

| Request field | Type | Rules |
|---|---|---|
| `name` | string | required, 2–160 characters; stored after `strip()` |
| `description` | string or null | at most 500 characters |
| `manager_membership_id` | UUID or null | must be a membership of the tenant; need not be a team member |
| `is_active` | boolean | default `true` |
| `member_ids` | list of UUID | default `[]`, at most 500; each must be a membership of the tenant; repeats are linked once |

| Status | `detail` | When |
|---|---|---|
| 201 | — | team and links created; audit event `TEAM_CREATED` |
| 400 | `Invalid team member or manager` | any referenced membership is not in the tenant |
| 409 | `A team with this name already exists` | `uq_teams_tenant_name` violated on flush |

### 4.11 PATCH /access/teams/{team_id}

- Handler: `update_team`. Request: `TeamUpdate` (`name`, `description`, `manager_membership_id`, `is_active`, all optional). Only fields present in the body are applied (`exclude_unset`); `is_active: null` is ignored; `manager_membership_id: null` clears the manager.

| Status | `detail` | When |
|---|---|---|
| 200 | — | team updated; audit event `TEAM_UPDATED` (written even when nothing changed) |
| 404 | `Team not found` | team not in the caller's tenant |
| 400 | `Invalid team manager` | manager is not a membership of the tenant |
| 400 | `Team name is required` | `name` sent as `null` |
| 409 | `A team with this name already exists` | duplicate name |

### 4.12 DELETE /access/teams/{team_id}

- Handler: `delete_team`. Returns 204 with no body. 404 `Team not found` outside the tenant. Writes `TEAM_DELETED` before deleting; `team_members` rows go with the team (ORM cascade and FK `CASCADE`).

### 4.13 POST /access/teams/{team_id}/members

- Handler: `add_team_member`. Request: `TeamMemberAdd` (`membership_id`). Response model: `TeamRead`. Success status: 201.
- 404 `Team not found`; 400 `Invalid team member` when the membership is not in the tenant; 409 `This user is already on the team`. Audit event `TEAM_MEMBER_ADDED`. The team's `is_active` flag is not checked.

### 4.14 DELETE /access/teams/{team_id}/members/{membership_id}

- Handler: `remove_team_member`. Response model: `TeamRead` (200, not 204).
- 404 `Team not found`; 404 `Team member not found`. Audit event `TEAM_MEMBER_REMOVED`.

### 4.15 GET /access/login-history

- Handler: `list_login_history`. Response model: `list[LoginHistoryRead]`.
- Reads `auth_sessions` joined to `users` and to `tenant_memberships` of the active tenant (any membership state), newest first.

| Query parameter | Type | Rules |
|---|---|---|
| `user_id` | UUID | optional |
| `status` | string | optional; `ACTIVE`, `ENDED` or `EXPIRED`, case-insensitive; anything else → 400 `Invalid session status` |
| `date_from`, `date_to` | date | optional; inclusive, compared in UTC |
| `limit` | integer | default 200, between 1 and 500 |

Response fields: `id`, `user_id`, `full_name`, `email`, `login_at` (`auth_sessions.created_at`), `ip_address`, `user_agent`, `expires_at`, `ended_at` (`revoked_at`), `status` (`ENDED` when revoked, `EXPIRED` when past `expires_at`, otherwise `ACTIVE`). `refresh_token_hash` is never selected. Failed sign-in attempts are not stored in `auth_sessions`, so they cannot appear.

---

## 4A. Public invitation routes (auth router)

Redeeming an invitation happens before the invitee has an account or a membership, so these two routes live in `backend/app/api/v1/auth.py` under `/api/v1/auth`, take no bearer token and no `X-Tenant-ID`, and are declared public in `scripts/audit/audit_rules.py`. The tenant is the one named by the invitation the token resolves to; nothing in the request can choose another.

| Method | Path | Purpose | Authorization | Status |
|---|---|---|---|---|
| POST | `/api/v1/auth/invitations/lookup` | Describe a valid, pending invitation before accepting | holder of the link token | Built |
| POST | `/api/v1/auth/invitations/accept` | Redeem the token: create or link the user, create the membership | holder of the link token | Built |

Both hash the presented token and look it up by `token_hash` (unique index). A token is usable only while the invitation is `pending`, `expires_at` is in the future and the tenant is active. Every other case (unknown, expired, revoked, accepted, tenant deactivated) returns the same 400 `This invitation link is invalid or has expired. Ask your administrator for a new invitation.`

Both share `invitation_accept_limiter`, sized like login (`LOGIN_MAX_ATTEMPTS` per `LOGIN_ATTEMPT_WINDOW_SECONDS`, per client address). Unusable links and wrong existing-account passwords count; when the limit is reached both routes return 429 with `Retry-After`. A successful acceptance clears the counter.

### 4A.1 POST /auth/invitations/lookup

- Handler: `lookup_invitation`. Request: `InvitationLookup` (`token`, 1–512 characters). Response model: `InvitationLookupRead`.
- Response: `email`, `tenant_name`, `role_name` (null when the invitation has no role, or its role no longer belongs to the inviting tenant), `expires_at`, `account_exists` (the invited email already has a user).
- Read only; writes nothing.

### 4A.2 POST /auth/invitations/accept

- Handler: `accept_invitation`. Request: `InvitationAccept`. Response model: `InvitationAcceptResult` (`status = "accepted"`, `message`, `email`, `tenant_name`, `account_created`).

| Request field | Rules |
|---|---|
| `token` | required, 1–512 characters |
| `full_name` | required (at least 2 characters after trimming) when no user has the invited email; ignored otherwise |
| `password` | new account: must meet the new-password policy (`NewPassword` in `schemas/auth.py`); existing account: that account's current password |

| Status | When |
|---|---|
| 200 | accepted (see below) |
| 400 | unusable link (same detail as above); or `The password does not match your existing PracROC account.` |
| 403 | the invited email belongs to a deactivated user (`This account is disabled. Contact your administrator.`) |
| 409 | the user is already an active member of the tenant (invitation stays pending); or a concurrent request won (integrity error) |
| 422 | missing name or weak password for a new account; body fails schema validation |
| 429 | throttled |

On success, in one transaction, with the invitation row locked (`SELECT ... FOR UPDATE`):

1. A new user is created (`email` from the invitation, the given `full_name`, hashed password), or the existing active user is linked after password verification. An existing user's name and password are never changed.
2. The `tenant_memberships` row is created with `role = "member"` and `role_id` = the invitation's role if it is still a role of the inviting tenant (otherwise null). A deactivated membership of the same user is reactivated instead, reset to `role = "member"` and the invited role, so a former owner or admin does not regain that standing.
3. The invitation gets `status = "accepted"`, `token_hash = null`, `accepted_at = now`, `accepted_user_id`.
4. An `INVITATION_ACCEPTED` audit event is written to the inviting tenant (section 5).

The invitee then signs in normally; the endpoint issues no tokens.

## 5. Audit events written

`_audit()` adds a `SecurityAuditEvent` (table `security_audit_events`, PR-048) in the same transaction as the change, with `event_category = "ACCESS"`, `module_code = "ACCESS"`, `outcome = "SUCCESS"`, `actor_reference` = caller's user id, `membership_reference` = caller's membership id and the details as JSON in `metadata_json`.

| Route | `event_type` | `action` | `target_reference_type` |
|---|---|---|---|
| PATCH members | `MEMBER_UPDATED` (only when a value changed) | `UPDATE` | `MEMBERSHIP` |
| POST invitations | `INVITATION_CREATED` | `CREATE` | `INVITATION` |
| POST invitations revoke | `INVITATION_REVOKED` | `REVOKE` | `INVITATION` |
| POST auth/invitations/accept | `INVITATION_ACCEPTED` (actor = the accepting user's id; membership = the new or reactivated membership; also IP and user agent; `metadata_json` holds `email`, `role_id`, `membership_id`, `account_created`, `membership_reactivated`, never the token or password) | `ACCEPT` | `INVITATION` |
| POST teams | `TEAM_CREATED` | `CREATE` | `TEAM` |
| PATCH teams | `TEAM_UPDATED` | `UPDATE` | `TEAM` |
| DELETE teams | `TEAM_DELETED` | `DELETE` | `TEAM` |
| POST team members | `TEAM_MEMBER_ADDED` | `ADD_MEMBER` | `TEAM` |
| DELETE team members | `TEAM_MEMBER_REMOVED` | `REMOVE_MEMBER` | `TEAM` |

`create_role` and the read routes write nothing; refused attempts (403 / 400) are not recorded.

---

## 6. Errors common to all endpoints and error body

Raised before the handler body by the dependencies:

| Status | `detail` | Source |
|---|---|---|
| 401 | `Authentication required` / `Invalid access token` / `Invalid user` | `get_current_user` |
| 400 | `X-Tenant-ID header is required` / `Invalid tenant ID` | `get_tenant_context` |
| 404 | `Tenant not found` | unknown or inactive tenant |
| 403 | `Tenant access denied` | caller has no active membership and is not a superuser |
| 403 | `Access administration permission required` | `_require_access_admin` |

`backend/app/core/exceptions.py` wraps every `HTTPException`, validation error and unhandled exception:

```json
{
  "detail": "Only an owner can modify an owner membership",
  "error": {
    "code": "forbidden",
    "message": "Only an owner can modify an owner membership",
    "request_id": "<X-Request-ID value>"
  }
}
```

Codes come from `ERROR_CODES`: `bad_request`, `unauthorized`, `forbidden`, `not_found`, `conflict`, `validation_error`, `internal_error` and others. For 422 the `detail` is a list of `{type, loc, msg}` objects (the rejected input is removed) and `message` is `Request validation failed`. An exception the handler does not catch, such as the duplicate-role-name integrity error in `create_role`, produces the generic `Internal server error` body with code `internal_error`.

---

## 7. Examples

Assign a role and reactivate a member:

```http
PATCH /api/v1/access/members/5d1f7c0e-2a44-4d0b-9b1e-0c8f3a6e7d21 HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 9a3b2c1d-0e4f-4a5b-8c6d-7e8f9a0b1c2d
Content-Type: application/json

{
  "role_id": "c2a1b3d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
  "is_active": true
}
```

```json
{
  "id": "5d1f7c0e-2a44-4d0b-9b1e-0c8f3a6e7d21",
  "user_id": "0f9e8d7c-6b5a-4c3d-2e1f-0a9b8c7d6e5f",
  "email": "reviewer@example.com",
  "full_name": "Asha Rao",
  "role_id": "c2a1b3d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
  "role_name": "Reviewer",
  "is_active": true,
  "membership_role": "member",
  "joined_at": null,
  "last_login_at": null,
  "teams": []
}
```

Create a team:

```http
POST /api/v1/access/teams HTTP/1.1
Authorization: Bearer <access token>
X-Tenant-ID: 9a3b2c1d-0e4f-4a5b-8c6d-7e8f9a0b1c2d
Content-Type: application/json

{
  "name": "Annual Filings",
  "description": "AOC-4 and MGT-7 preparation",
  "manager_membership_id": "5d1f7c0e-2a44-4d0b-9b1e-0c8f3a6e7d21",
  "member_ids": ["5d1f7c0e-2a44-4d0b-9b1e-0c8f3a6e7d21"]
}
```

```json
{
  "id": "7b6a5c4d-3e2f-4a1b-9c8d-7e6f5a4b3c2d",
  "name": "Annual Filings",
  "description": "AOC-4 and MGT-7 preparation",
  "is_active": true,
  "manager_membership_id": "5d1f7c0e-2a44-4d0b-9b1e-0c8f3a6e7d21",
  "manager_user_id": "0f9e8d7c-6b5a-4c3d-2e1f-0a9b8c7d6e5f",
  "manager_name": "Asha Rao",
  "members": [
    {
      "membership_id": "5d1f7c0e-2a44-4d0b-9b1e-0c8f3a6e7d21",
      "user_id": "0f9e8d7c-6b5a-4c3d-2e1f-0a9b8c7d6e5f",
      "full_name": "Asha Rao",
      "email": "reviewer@example.com",
      "is_active": true
    }
  ],
  "created_at": "2026-10-03T09:30:00Z",
  "updated_at": "2026-10-03T09:30:00Z"
}
```

The identifiers, names and timestamps above are illustrative values, not captured output.

---

## 8. Planned endpoints (not declared in the router)

These are proposals needed to meet [REQUIREMENTS.md](REQUIREMENTS.md). Names may change at implementation time.

| Method | Path | Purpose | Requirement | Status |
|---|---|---|---|---|
| GET | `/api/v1/access/roles/{role_id}` | Read one role | REQ-UAC-BE-005 | Planned |
| PATCH | `/api/v1/access/roles/{role_id}` | Rename, describe, replace permission set | REQ-UAC-BE-005 | Planned |
| DELETE | `/api/v1/access/roles/{role_id}` | Delete a non-system role | REQ-UAC-BE-005 | Planned |
| POST | `/api/v1/access/invitations/{invitation_id}/resend` | Issue a new token and expiry | REQ-UAC-BE-011 | Planned |
| PATCH | `/api/v1/access/members/{membership_id}/membership-role` | Change `owner` / `admin` / `member`, with last-owner guard | REQ-UAC-BE-015 | Planned |

REQ-UAC-BE-010 (accept) is built as `POST /api/v1/auth/invitations/accept` (section 4A), not under `/access`.

Planned cross-cutting changes: pagination and search on the member, role and team lists, and offset paging on invitations (REQ-UAC-API-007); `require_permission` in place of `_require_access_admin` (REQ-UAC-BE-002); 409 for a duplicate role name (REQ-UAC-BE-004).

---

## 9. Related API surface

- `GET /api/v1/tenants/{tenant_id}/members` (PR-003, `backend/app/api/v1/tenants.py`) also lists memberships, without user or role names and for any tenant member.
- `/api/v1/rbac/*` (PR-047, `backend/app/api/v1/rbac.py`) manages the separate `rbac_*` role model. See [README.md](README.md), "Relation to PR-047 enterprise RBAC".
- `/api/v1/security/audit-events` (PR-048, `backend/app/api/v1/security.py`) lists the `security_audit_events` rows this router writes.
