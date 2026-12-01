# PR-002-authentication — DATABASE.md

## 1. Purpose

This document defines the database design and persistence requirements for **PR-002 — Authentication** of **PracROC**.

PR-002 extends the PostgreSQL and SQLAlchemy foundation established under **PR-001 — Foundation**.

The authentication database layer must securely support:

- users
- password hashes
- authentication sessions
- refresh-token lifecycle
- session revocation
- password reset
- account status
- security-event correlation
- future tenancy integration
- future roles and permissions integration

Column tables below are taken from the models in `backend/app/models/` and from `backend/migrations/versions/0002_authentication.py` as read on 2026-10-03. Part B (below) proposes further tables and columns (`email_normalized`, `status`, `locked_until`, `auth_login_attempts`, `auth_events`, `email_verification_tokens`); none of them exists in the code.

---

## 2. Database Scope

PR-002 introduces or extends authentication-related persistence for:

```text
users
auth_sessions
password_reset_tokens
```

| Table | Model | Rows represent |
|---|---|---|
| `users` | `User` (`models/user.py`) | A platform-wide identity with its credential |
| `auth_sessions` | `AuthSession` (`models/auth_session.py`) | One issued refresh token |
| `password_reset_tokens` | `PasswordResetToken` (`models/password_reset.py`) | One reset request for an active user |

---

## 3. Table: users

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4`; no server default |
| `email` | `VARCHAR(320)` | No | Stored lower-cased by the application; unique |
| `full_name` | `VARCHAR(200)` | No | |
| `password_hash` | `VARCHAR(255)` | No | bcrypt hash produced by passlib |
| `is_active` | `BOOLEAN` | No | Server default `true` |
| `is_superuser` | `BOOLEAN` | No | Server default `false` |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No | Python default `datetime.utcnow` (from `TimestampMixin`); no server default |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No | Python default and `onupdate` `datetime.utcnow`; no server default |

Constraints and indexes created by the migration:

| Name | Kind | Columns |
|---|---|---|
| (unnamed in the migration) | Primary key | `id` |
| `uq_users_email` | Unique constraint | `email` |
| `ix_users_email` | Index (non-unique) | `email` |

Relationships declared on the model: `sessions` → `AuthSession` (`cascade="all, delete-orphan"`), and `tenant_memberships` → `TenantMembership` (added by PR-003).

---

## 4. Table: auth_sessions

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4` |
| `user_id` | `UUID` | No | Foreign key to `users.id`, `ON DELETE CASCADE` |
| `refresh_token_hash` | `VARCHAR(128)` | No | SHA-256 hex digest (64 characters) of the opaque refresh token; unique |
| `user_agent` | `VARCHAR(500)` | Yes | `User-Agent` request header at login or refresh, stored as received |
| `ip_address` | `VARCHAR(64)` | Yes | `request.client.host` |
| `expires_at` | `TIMESTAMP WITH TIME ZONE` | No | Creation time plus `refresh_token_days` |
| `revoked_at` | `TIMESTAMP WITH TIME ZONE` | Yes | Set by logout, rotation on refresh, `POST /auth/sessions/{session_id}/revoke`, password change (other sessions) and reset confirmation (all sessions) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No | Python default `datetime.utcnow`; no server default |

| Name | Kind | Columns |
|---|---|---|
| (unnamed) | Primary key | `id` |
| (unnamed) | Foreign key | `user_id` → `users.id`, `ondelete="CASCADE"` |
| `uq_auth_sessions_refresh_token_hash` | Unique constraint | `refresh_token_hash` |
| `ix_auth_sessions_user_id` | Index | `user_id` |
| `ix_auth_sessions_refresh_token_hash` | Index (non-unique) | `refresh_token_hash` |

The table has no `updated_at`; the model does not use `TimestampMixin`.

---

## 5. Table: password_reset_tokens

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4` |
| `user_id` | `UUID` | No | Foreign key to `users.id`, `ON DELETE CASCADE` |
| `token_hash` | `VARCHAR(128)` | No | SHA-256 hex digest of the opaque reset token; unique |
| `expires_at` | `TIMESTAMP WITH TIME ZONE` | No | Creation time plus `password_reset_minutes` |
| `used_at` | `TIMESTAMP WITH TIME ZONE` | Yes | Set when the token is redeemed by `password_reset_confirm`, when another token of the same user is redeemed, or when the user changes password (`change_password`) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No | Python default `datetime.utcnow`; no server default |

| Name | Kind | Columns |
|---|---|---|
| (unnamed) | Primary key | `id` |
| (unnamed) | Foreign key | `user_id` → `users.id`, `ondelete="CASCADE"` |
| `uq_password_reset_tokens_token_hash` | Unique constraint | `token_hash` |
| `ix_password_reset_tokens_user_id` | Index | `user_id` |
| `ix_password_reset_tokens_token_hash` | Index (non-unique) | `token_hash` |

---

## 6. Tenant Isolation

None of the three tables has a `tenant_id`, and none should. A user is a platform-wide identity that may belong to several tenants; the link is `tenant_memberships` (PR-003), which carries `tenant_id` and `user_id`. Sessions and reset tokens belong to a user. The API reads them either by the digest of a token the caller presents, or, for the signed-in session routes, with an explicit `user_id == current_user.id` filter (`list_sessions`, `revoke_session`, the `user_id` check in `current_session`, and the bulk revocations in `change_password`).

Consequence for later batches: any query that joins from tenant data to `users` must filter through `tenant_memberships`, otherwise it can expose identities from other tenants.

---

## 7. Status and Enum Values

There are no status or enum columns. State is derived:

```text
user      active        is_active = true
          deactivated   is_active = false

session   active        revoked_at IS NULL AND expires_at > now()
          revoked       revoked_at IS NOT NULL
          expired       expires_at <= now()

reset     issued        used_at IS NULL AND expires_at > now()
          used          used_at IS NOT NULL        (redeemed, or retired by another reset or a password change)
          expired       expires_at <= now()
```

---

## 8. History Tables

None owned by this batch. `auth_sessions` is itself the record of sign-ins and token rotations: rows are revoked, never updated otherwise and never deleted by the application. There is no table of failed login attempts; failures are counted in process memory only.

Account changes (profile update, password change and its failures, session revoke, reset completion) are written by the router to `security_audit_events`, a tenant-scoped table owned by [PR-048-audit-security](../PR-048-audit-security/README.md), one row per active tenant membership of the user. Login, refresh, logout and reset requests are not recorded there.

---

## 9. Integrity Gaps

1. **Model and migration express email uniqueness differently.** The model declares `unique=True, index=True` on `users.email`; the migration creates the named constraint `uq_users_email` and a separate non-unique `ix_users_email`. The same pattern applies to `refresh_token_hash` and `token_hash`. Each of these columns therefore has two indexes in the database (the one backing the unique constraint and the explicit one). Whether Alembic autogenerate reports a difference was not checked.
2. **Primary and foreign keys are unnamed in the migration.** `models/base.py` defines a naming convention (`pk_%(table_name)s`, `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`). `backend/migrations/env.py` passes `Base.metadata` as `target_metadata`, and Alembic builds `op.create_table` tables with that metadata's naming convention, so by reading the source the constraints are expected to be named `pk_users`, `pk_auth_sessions`, `fk_auth_sessions_user_id_users` and so on. This was not confirmed against a database; the names exist only by convention, not in the migration text.
3. **Timestamp defaults are naive.** `datetime.utcnow` returns a datetime without a timezone for columns declared timezone-aware, while the router writes `datetime.now(timezone.utc)` into `expires_at` and `revoked_at`. There is no server-side default, so a row inserted outside the ORM must supply the timestamps.
4. **Email case is enforced only by the application.** The unique constraint is case-sensitive; nothing in the database stops `A@x.in` and `a@x.in` being inserted by a script that skips normalisation.
5. **No link between a session and its replacement.** Rotation revokes the old row and inserts a new one with no `replaced_by` or family identifier, so reuse of a rotated token cannot be traced to the sessions that followed.
6. **Several live reset tokens per user.** A new request does not invalidate earlier unexpired tokens; they are retired only when one of them is redeemed or the user changes password.
7. **No check constraint** ties `expires_at` to be later than `created_at`.
8. **Missing columns for the target design:** `users.last_login_at`, lock or failed-attempt state, MFA enrolment, `password_changed_at`.

---

## 10. Data Retention and Immutability

- `password_hash` is replaced in place by `change_password` and `password_reset_confirm`. Previous hashes are not kept; a password-history rule would need a new table.
- Session and reset-token rows are never deleted by the application and no cleanup job exists. Both tables grow with every login, refresh and reset request.
- Deleting a user cascades to that user's sessions and reset tokens at the database level. The API has no user-delete route. Deactivation (`is_active = false`) is the intended way to remove access because it keeps the rows that later batches reference as actors, but no API route sets `users.is_active` either; today it can only be changed directly in the database.
- The only code that inserts a `users` row is `backend/scripts/create_admin.py`, which always sets `is_superuser = true`. Creating ordinary users belongs to PR-004 (invitation acceptance is not implemented).
- `user_agent` and `ip_address` are personal data. A retention period for revoked and expired sessions must be defined before production use.
- Raw refresh and reset tokens are never persisted; only digests are stored, and a digest cannot be turned back into a usable token.

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Purpose

This document defines the database schema requirements for PR-002 Authentication.

### B.2 Core Tables

Recommended:

```text
users
auth_sessions
auth_refresh_tokens or rotation-history equivalent
password_reset_tokens
email_verification_tokens
auth_login_attempts
auth_events
```

Exact table split may vary if existing repository structures already satisfy requirements.

### B.3 Users Authentication Fields

User credential entity should support:

```text
id
email
email_normalized
password_hash
status
email_verified_at
password_changed_at
locked_until
failed_login_count or derived lockout state
created_at
updated_at
```

Do not store plaintext password.

### B.4 User Email Indexes

Recommended:

```text
unique(email_normalized)
```

If users are tenant-local instead of globally identifiable, uniqueness scope must match the final identity architecture.

PR-002 should prefer a stable platform identity that can later have tenant memberships.

### B.5 auth_sessions

Suggested columns:

```text
id
user_id
refresh_token_hash
refresh_token_version
created_at
last_seen_at
expires_at
revoked_at
revocation_reason
created_ip
last_ip
user_agent
device_label
request_id_created
```

Optional:

```text
compromised_at
```

### B.6 auth_sessions Constraints

- user_id required
- refresh_token_hash unique where current hash stored directly
- expires_at required
- revoked session remains historical
- no raw refresh token

### B.7 auth_sessions Indexes

Recommended:

```text
(user_id, revoked_at)
(user_id, expires_at)
(refresh_token_hash)
(expires_at)
```

### B.8 Refresh Rotation History

For reliable token-reuse detection, use either:

```text
auth_refresh_tokens
```

or equivalent lineage data.

Suggested:

```text
id
session_id
token_hash
generation
issued_at
expires_at
used_at
revoked_at
replaced_by_id
```

### B.9 Refresh Token Constraints

- token hash unique
- generation monotonic per session
- one current valid token per session where design requires
- used tokens cannot be reused

### B.10 password_reset_tokens

Suggested columns:

```text
id
user_id
token_hash
created_at
expires_at
used_at
requested_ip
request_id
```

### B.11 Password Reset Indexes

```text
token_hash UNIQUE
(user_id, created_at)
(expires_at)
```

### B.12 Email Verification Tokens

If included:

```text
id
user_id
token_hash
created_at
expires_at
used_at
```

Same single-use requirements apply.

### B.13 auth_login_attempts

Suggested:

```text
id
user_id nullable
identifier_fingerprint
success
failure_code
source_ip
user_agent
request_id
created_at
```

Do not store password.

### B.14 Login Attempt Indexes

Recommended:

```text
(identifier_fingerprint, created_at)
(source_ip, created_at)
(user_id, created_at)
```

These support throttling/lockout analysis.

### B.15 auth_events

Suggested:

```text
id
user_id nullable
session_id nullable
event_type
request_id
source_ip
user_agent
metadata JSONB
created_at
```

Metadata must not store secrets.

### B.16 Password Hash Column

Use sufficient text length.

Example:

```text
TEXT
```

Do not use a length that may truncate future hash formats.

### B.17 Token Hash Columns

Store token digest as:

```text
BYTEA
```

or fixed-length hex/base64 text.

Choice must be consistent.

### B.18 IP Addresses

PostgreSQL INET may be used.

### B.19 User Agent

User-agent strings should have bounded storage length or use TEXT.

### B.20 Timestamps

Use:

```text
TIMESTAMPTZ
```

and UTC semantics.

### B.21 Session Expiry

Expired sessions may remain for security history according to retention policy.

Do not hard-delete immediately unless policy requires.

### B.22 Session Cleanup

Provide scheduled cleanup/archive policy for old expired/revoked sessions.

### B.23 Token Cleanup

Expired reset/verification token records should be periodically removed or archived according to retention policy.

### B.24 Transaction Requirements

The following must be transactional:

- session creation + refresh-token persistence
- refresh rotation
- password reset completion
- password change + required session revocation
- session revocation

### B.25 Refresh Rotation Concurrency

Use row locking/versioning/conditional updates so two refresh requests cannot both succeed on the same token.

### B.26 Migration Requirements

PR-002 migration must:

- create required auth tables
- create indexes
- create constraints
- preserve existing users if upgrading
- never create plaintext credential columns

Alembic revision ID must be <= 32 characters.

### B.27 Required Tests

Database tests must verify:

- password hash stored
- raw password absent
- raw refresh token absent
- refresh token hash unique
- reset token single-use state
- session revocation
- expired-session queries
- concurrent refresh protection
- migration fresh upgrade

### B.28 Definition of Done

Authentication database design is complete when all credential/session/reset/login-history data is stored securely, indexed appropriately, migration-controlled, concurrency-safe, and verified through tests.
