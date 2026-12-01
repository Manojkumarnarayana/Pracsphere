# PR-056-security-auth-hardening — DATABASE.md

## 1. Purpose

PR-056 makes no schema change: it creates no table, alters no column and ships no migration. The audit runner reads Python source only and never opens a database connection. This document states that, describes what the runner inspects in relation to persistence, and gives a reference of the tables the hardened authentication paths read and write so a security reviewer can check the storage of credentials and tokens without opening five model files. Column facts are taken from the model files named in each section; the tables are owned by PR-002, PR-003 and PR-048.

---

## 2. Schema impact

| Item | Value |
|---|---|
| Tables created | none |
| Tables altered | none |
| Migration | none (see MIGRATION.md) |
| Database access by the runner | none (`security_auth_audit.py` imports `json`, `re`, `pathlib`, `audit_rules` only) |
| Database access by the generator | `alembic upgrade head` as a verification step in `scripts/P056.ps1` |

---

## 3. What the audit inspects about persistence

- `scan_password_hashing` flags `hashlib.md5` / `hashlib.sha1` in any file mentioning "password" (`CRITICAL`) and, as `LOW`, password-related non-schema files without a hash marker. `backend/app/models/password_reset.py` and `backend/app/models/__init__.py` are two of the seven Low findings in the current report (2026-10-03T11:31:19 UTC): the model stores `token_hash`, not a password, and `__init__.py` only re-exports the model.
- `scan_token_expiry` lists model files that mention tokens (`auth_session.py`, `dsc_certificate.py`, `invitation.py`, `password_reset.py`) in `token_files`; none creates a token, so none can be flagged.
- The runner does not check migrations (`PR-055` does), indexes, constraints or row-level tenant scoping of queries. Tenant scoping of SQL is reviewed only by the presence of `get_tenant_context` in the router text.

---

## 4. Tables the hardened auth paths touch

### 4.1 `users` — `backend/app/models/user.py` (PR-002, `0002_authentication.py`)

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| id | UUID | no | `uuid4`, PK |
| email | String(320) | no | unique constraint `uq_users_email`, index `ix_users_email`; looked up lower-cased by `repositories/users.py:get_user_by_email` |
| full_name | String(200) | no | editable through `PATCH /auth/me` only |
| password_hash | String(255) | no | bcrypt via passlib; replaced by change-password and reset-confirm |
| is_active | Boolean | no | `True`; inactive users fail `get_current_user`, login, refresh and reset-confirm |
| is_superuser | Boolean | no | `False`; bypasses tenant membership in `get_tenant_context`, required by `require_platform_admin` |
| created_at, updated_at | DateTime(tz) | no | `TimestampMixin` |

### 4.2 `auth_sessions` — `backend/app/models/auth_session.py` (PR-002)

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| id | UUID | no | `uuid4`, PK |
| user_id | UUID | no | FK `users.id` `ondelete=CASCADE`, index `ix_auth_sessions_user_id` |
| refresh_token_hash | String(128) | no | SHA-256 hex of the opaque token; unique constraint `uq_auth_sessions_refresh_token_hash`, index `ix_auth_sessions_refresh_token_hash` |
| user_agent | String(500) | yes | from the request |
| ip_address | String(64) | yes | `request.client.host` |
| expires_at | DateTime(tz) | no | now + `refresh_token_days` |
| revoked_at | DateTime(tz) | yes | set by refresh (rotation), logout, change-password, reset-confirm, session revoke |
| created_at | DateTime(tz) | no | `datetime.utcnow` default |

The raw refresh token is returned once in `TokenPair` and never stored. `GET /access/login-history` and `GET /settings/security/sessions` select from this table without the hash column.

### 4.3 `password_reset_tokens` — `backend/app/models/password_reset.py` (PR-002)

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| id | UUID | no | `uuid4`, PK |
| user_id | UUID | no | FK `users.id` `ondelete=CASCADE`, index `ix_password_reset_tokens_user_id` |
| token_hash | String(128) | no | SHA-256 hex; unique constraint `uq_password_reset_tokens_token_hash`, index `ix_password_reset_tokens_token_hash`; row locked `FOR UPDATE` on confirm |
| expires_at | DateTime(tz) | no | now + `password_reset_minutes` (default 30) |
| used_at | DateTime(tz) | yes | set on redemption; also set for all outstanding rows of the user on change-password and reset-confirm |
| created_at | DateTime(tz) | no | `datetime.utcnow` default |

### 4.4 `tenant_memberships` — `backend/app/models/tenant_membership.py` (PR-003)

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| id | UUID | no | PK |
| tenant_id | UUID | no | FK `tenants.id` `ondelete=CASCADE`, index |
| user_id | UUID | no | FK `users.id` `ondelete=CASCADE`, index |
| role | String(50) | no | `"member"`; free text, guards compare against `owner`, `admin`, `superuser` |
| role_id | UUID | yes | FK `roles.id` `ondelete=SET NULL`, index; the single role `require_permission` evaluates |
| is_active | Boolean | no | `True`; only active rows satisfy `get_membership` |
| created_at, updated_at | DateTime(tz) | no | `TimestampMixin` |

Unique constraint `uq_tenant_memberships_tenant_user (tenant_id, user_id)`.

### 4.5 `security_audit_events` — `backend/app/models/security_audit_event.py` (PR-048, `0048_audit_security.py`)

Columns written by `api/v1/auth.py:_record_account_event`: `tenant_id` (FK `tenants.id` CASCADE, index), `event_category="ACCOUNT"`, `event_type`, `event_at`, `actor_reference` (user email), `ip_address`, `user_agent` (truncated to 500), `module_code="AUTH"`, `target_reference_type="user"`, `target_reference_id` (user id), `action`, `outcome` (`SUCCESS`/`FAILURE`), `before_json`, `after_json`. Columns left null by this path: `entity_id`, `membership_reference`, `request_reference`, `session_reference`, `device_reference`, `metadata_json`, `previous_event_hash`, `event_hash`, `notes`. Indexes from the migration: `ix_security_audit_events_tenant_id`, `_entity_id`, `_category`, `_event_type`.

---

## 5. Tenant isolation statement

- `users`, `auth_sessions`, `password_reset_tokens` are account-level tables without `tenant_id`; access is scoped by `user_id == current_user.id` in every `/auth/*` query.
- `tenant_memberships` and `security_audit_events` carry an indexed `tenant_id`. Account events are fanned out to every tenant the user is an active member of, so a tenant admin sees the events of their own members only.
- Cross-tenant reference validation is not relevant to this batch's tables.

---

## 6. Status and enum values

- `security_audit_events.event_type` written here: `PROFILE_UPDATED`, `PASSWORD_CHANGE_FAILED`, `PASSWORD_CHANGED`, `SESSION_REVOKED`, `PASSWORD_RESET_COMPLETED`. `outcome`: `SUCCESS`, `FAILURE`. Free text at the column level (String), not a database enum.
- `tenant_memberships.role`: free text; recognised values `owner`, `admin`, `member`; `superuser` is a synthetic `membership_role` for a superuser without membership, never stored.

---

## 7. Integrity gaps

1. `auth_sessions.created_at` and `password_reset_tokens.created_at` default to naive `datetime.utcnow`; `auth.py:_as_utc` compensates when comparing.
2. `tenant_memberships.role` and `security_audit_events.event_type/outcome` are free text without a CHECK constraint.
3. `security_audit_events.previous_event_hash` / `event_hash` exist, but the auth path leaves them null and `api/v1/security.py:POST /security/audit-events` copies whatever the client supplies; no server computes or verifies a chain, so immutability is by convention only.
4. No table records failed login attempts; the throttle state is in process memory and lost on restart.
5. No `user_security` / MFA table exists for the planned second factor.

---

## 8. Data retention and immutability

- Session and reset rows are never deleted by the application; `revoked_at` / `used_at` are set instead. Retention of expired rows is an operational decision not implemented in code.
- Security audit events are append-only by convention; no UPDATE/DELETE path exists in `auth.py`. There is no retention policy.
- Audit report files under `docs/audits/` are regenerated in place by the runner; keep the previous version in git history when comparing runs.
