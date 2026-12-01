# PR-002-authentication — REQUIREMENTS.md

## 1. Purpose

This document defines the complete functional, technical, security, frontend, backend, database, migration, and testing requirements for **PR-002 — Authentication** of **PracROC**.

PR-002 extends the shared platform foundation established under **PR-001 — Foundation** and provides the authentication layer required by future tenancy, user-access, role, permission, and protected-module features.

Each requirement is one testable statement with a status: `Built`, `Partial` or `Planned`. Status reflects a static review of the working tree on 2026-10-03; nothing was executed. Part B (below) uses its own `AUTH-FR-*` numbering for target requirements (lockout, email verification, refresh-reuse detection and others); where it describes behaviour, the status of the built code is the one recorded in these `REQ-AUTH-*` tables.

---

## 2. Core Objective

PR-002 must provide a secure and reusable authentication architecture that supports:

- user authentication
- secure password storage
- access credentials
- refresh sessions
- session revocation
- current-user resolution
- password reset
- frontend login
- protected routes
- logout
- session expiry handling
- authentication errors
- account status enforcement
- security-event hooks
- future tenancy integration
- future role/permission integration

---

## 3. Scope

### In Scope

PR-002 includes:

- authentication user model
- password hashing
- authentication session model
- password reset model
- login API
- refresh API
- logout API
- current-user API
- password-reset request API
- password-reset confirmation API
- profile update, password change and session management API
- authentication dependency
- session revocation
- refresh-token rotation
- account status
- frontend login page
- frontend auth store/provider
- shared authenticated API client integration
- protected route wrapper
- logout flow
- password-reset UI
- authentication migrations
- authentication tests
- authentication security baseline
- MFA foundation (master plan item; no design exists yet)

### Out of Scope

PR-002 does not fully implement:

- tenant administration
- role management
- permissions management
- advanced user administration
- SSO
- identity federation
- enterprise directory integration

These belong to later specifications unless explicitly introduced earlier.

---

## 4. Foundation Dependency

PR-002 must extend **PR-001 — Foundation**.

It must reuse the shared API base path, router structure, error format, request ID middleware, logging, configuration, PostgreSQL, SQLAlchemy, Alembic, frontend application shell, shared API client, test infrastructure and security conventions.

PR-002 must not create parallel foundation infrastructure.

---

## 5. Backend Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-BE-001 | An authentication backend module must exist. | Built | `backend/app/api/v1/auth.py`, `backend/app/services/auth.py` |
| REQ-AUTH-BE-002 | Authentication logic must be separated from route handlers. | Partial | Credential check and session creation are in `services/auth.py`; reset-token creation and redemption, password change, session listing and revocation, and account events are written inline in the router |
| REQ-AUTH-BE-003 | A dedicated authentication service layer must exist. | Built | `services/auth.py`: `authenticate_user`, `create_session`, `get_session_by_refresh_token`, `is_session_valid` |
| REQ-AUTH-BE-004 | Authentication schemas must be separated from database models. | Built | `backend/app/schemas/auth.py`, `schemas/user.py` |
| REQ-AUTH-BE-005 | Authentication routes must register through the shared `/api/v1` router hierarchy. | Built | `backend/app/api/router.py` includes `auth_router` with `settings.api_prefix` |
| REQ-AUTH-BE-006 | Authentication must use shared PR-001 error handling. | Built | Handlers raise `HTTPException`; `core/exceptions.py` shapes the body |
| REQ-AUTH-BE-007 | Authentication must use shared request IDs. | Built | `RequestContextMiddleware` applies to all routes |
| REQ-AUTH-BE-008 | Authentication must use shared structured logging. | Partial | Requests get the shared access log line; the module logs one `account event` line per account change, nothing for login, refresh or logout |
| REQ-AUTH-BE-009 | Authentication must support future tenancy context. | Built | `core/tenancy.py:get_tenant_context` depends on `get_current_user` |
| REQ-AUTH-BE-010 | Authentication must support future authorization checks. | Built | `core/permissions.py` and `core/rbac.py` evaluate the authenticated caller |
| REQ-AUTH-BE-011 | A single dependency must resolve the current user from the bearer token and reject missing, malformed, expired or wrong-type tokens and inactive users with 401. | Built | `backend/app/api/deps.py:get_current_user` |
| REQ-AUTH-BE-012 | Token lifetimes and throttle limits must be configuration values. | Built | `core/config.py`: `access_token_minutes`, `refresh_token_days`, `password_reset_minutes`, `login_*`, `password_reset_*` |
| REQ-AUTH-BE-013 | A bootstrap command must create the first platform administrator without an API call. | Built | `backend/scripts/create_admin.py` |
| REQ-AUTH-BE-014 | Password-reset confirmation must verify the token, set the new password hash, mark the token used and revoke the user's sessions. | Built | `password_reset_confirm` in `backend/app/api/v1/auth.py` |
| REQ-AUTH-BE-015 | A reset request for an active user must hand the raw token to a delivery adapter. | Planned | Raw token is discarded |

---

## 6. User Model Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-USR-001 | A user authentication model must exist. | Built | `backend/app/models/user.py` |
| REQ-AUTH-USR-002 | The user model must support a stable primary identifier (UUID). | Built | `id` is `UUID(as_uuid=True)`, default `uuid.uuid4` |
| REQ-AUTH-USR-003 | Email must be unique and compared case-insensitively. | Built | Unique constraint; `Email` type and `get_user_by_email` lower-case the value |
| REQ-AUTH-USR-004 | The model must carry an account-active flag that is enforced on login, refresh and every authenticated request. | Built | `is_active`; `authenticate_user`, `refresh`, `get_current_user` |
| REQ-AUTH-USR-005 | The model must record last successful login and support a locked state. | Planned | No such columns |

---

## 7. Database Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-DB-001 | `users`, `auth_sessions` and `password_reset_tokens` must be created by an Alembic migration. | Built | `0002_authentication.py` |
| REQ-AUTH-DB-002 | Session and reset-token rows must reference `users.id` with `ON DELETE CASCADE`. | Built | Migration `ForeignKeyConstraint(..., ondelete="CASCADE")` |
| REQ-AUTH-DB-003 | Refresh-token and reset-token digests must be unique and indexed. | Built | `uq_auth_sessions_refresh_token_hash`, `uq_password_reset_tokens_token_hash` and matching indexes |
| REQ-AUTH-DB-004 | All timestamps must be timezone-aware. | Partial | Columns are `DateTime(timezone=True)`; model defaults use naive `datetime.utcnow` |
| REQ-AUTH-DB-005 | Model metadata and migration must describe the same constraints. | Partial | `users.email` is `unique=True, index=True` in the model but a named unique constraint plus a non-unique index in the migration |
| REQ-AUTH-DB-006 | Expired and revoked sessions and reset tokens must be purged on a schedule. | Planned | No job; no worker infrastructure |
| REQ-AUTH-DB-007 | A rotated session must record the session that replaced it. | Planned | No such column |

---

## 8. API Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-API-001 | `POST /api/v1/auth/login` must return an access token and a refresh token for valid credentials of an active user. | Built | `login` |
| REQ-AUTH-API-002 | Login must answer 401 with one generic message for an unknown email, a wrong password and an inactive account. | Built | `"Invalid email or password"` |
| REQ-AUTH-API-003 | `POST /api/v1/auth/refresh` must rotate the refresh token and refuse revoked, expired or unknown tokens with 401. | Built | `refresh` |
| REQ-AUTH-API-004 | `POST /api/v1/auth/logout` must revoke the presented refresh session and be idempotent. | Built | `logout` |
| REQ-AUTH-API-005 | `GET /api/v1/auth/me` must return the caller's profile without the password hash. | Built | `me`, `UserRead` |
| REQ-AUTH-API-006 | `POST /api/v1/auth/password-reset/request` must return the same response whether or not the account exists. | Built | `password_reset_request` |
| REQ-AUTH-API-007 | `POST /api/v1/auth/password-reset/confirm` must reset the password for a valid, unused, unexpired token and answer 400 otherwise. | Built | `password_reset_confirm`; `INVALID_RESET_LINK_DETAIL` |
| REQ-AUTH-API-008 | Throttled requests must receive 429 with a `Retry-After` header. | Built | `_reject_if_throttled` |
| REQ-AUTH-API-009 | Endpoints to list the caller's sessions and to revoke one or all of them must exist. | Partial | `GET /auth/sessions`, `POST /auth/sessions/current`, `POST /auth/sessions/{session_id}/revoke` exist; there is no revoke-all endpoint |
| REQ-AUTH-API-010 | The OpenAPI schema must declare the bearer security scheme. | Planned | `get_current_user` reads a plain `Authorization` header parameter |
| REQ-AUTH-API-011 | `PATCH /api/v1/auth/me` must change only the caller's `full_name` and reject any other field. | Built | `update_me`, `ProfileUpdate` (`extra="forbid"`) |
| REQ-AUTH-API-012 | `POST /api/v1/auth/change-password` must require the current password, apply the password policy and revoke the caller's other sessions. | Built | `change_password` |

---

## 9. Frontend Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-FE-001 | An unauthenticated visitor must see the login page for any application URL. | Built | `routes/ProtectedRoute.tsx` |
| REQ-AUTH-FE-002 | The login form must validate email and password before calling the API and show an error on failure. | Built | `pages/LoginPage.tsx` |
| REQ-AUTH-FE-003 | "Remember me" off must keep the session in `sessionStorage`; on must keep it in `localStorage`. | Built | `store/authStore.ts` |
| REQ-AUTH-FE-004 | Every API request must carry the bearer token. | Built | `api/client.ts` request interceptor |
| REQ-AUTH-FE-005 | A 401 on a non-auth request must trigger one shared refresh and one retry; a failed refresh must return the user to login. | Built | `api/client.ts` response interceptor |
| REQ-AUTH-FE-006 | Sign-out must revoke the server session, clear tokens and clear cached data. | Partial | `App.tsx:signOut` does all three but leaves the persisted tenant selection |
| REQ-AUTH-FE-007 | The login page must distinguish invalid credentials, throttling (429) and connectivity failures. | Planned | One message for every failure |
| REQ-AUTH-FE-008 | A forgot-password screen must submit the email and show a neutral confirmation. | Built | `pages/auth/ForgotPasswordPage.tsx` |
| REQ-AUTH-FE-009 | A reset-password screen must take the token from the link, collect and confirm the new password and report the outcome. | Built | `pages/auth/ResetPasswordPage.tsx` |
| REQ-AUTH-FE-010 | Auth screens must be reachable while signed out (public routes outside the guard). | Built | `routes/ProtectedRoute.tsx` handles `#forgot-password` and `#reset-password` |
| REQ-AUTH-FE-011 | An MFA verification screen must exist when MFA is enabled for the account. | Planned | — |
| REQ-AUTH-FE-012 | A profile screen must let the signed-in user change their name and password and list and revoke their sessions. | Built | `pages/shell/UserProfilePage.tsx` (`#profile`) |

---

## 10. Security Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-SEC-001 | Passwords must be stored only as bcrypt hashes. | Built | `core/security.py:hash_password` |
| REQ-AUTH-SEC-002 | Refresh and reset tokens must be stored only as digests. | Built | `hash_opaque_token` (SHA-256) |
| REQ-AUTH-SEC-003 | Only signed tokens with `type=access` and `exp`, `iat`, `sub` may authenticate a request. | Built | `decode_access_token` |
| REQ-AUTH-SEC-004 | The signing algorithm must be allow-listed and weak secrets refused outside local environments. | Built | `core/config.py:_validate_security_settings` |
| REQ-AUTH-SEC-005 | Login time must not differ between known and unknown accounts. | Built | `burn_password_verification` |
| REQ-AUTH-SEC-006 | Failed logins must be throttled per client and account and per client. | Partial | `AttemptLimiter`; state is per process |
| REQ-AUTH-SEC-007 | Validation errors must never echo submitted credentials. | Built | `core/exceptions.py:validation_exception_handler` |
| REQ-AUTH-SEC-008 | Reuse of a rotated refresh token must revoke every session descended from it. | Planned | — |
| REQ-AUTH-SEC-009 | A password policy beyond minimum length must be enforced on every path that sets a password. | Partial | `NewPassword` on change and reset; `create_admin.py` applies none |
| REQ-AUTH-SEC-010 | Refresh tokens must not be readable by page scripts. | Planned | Tokens are in web storage |

---

## 11. Audit Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-AUD-001 | Each session must record creation time, user agent, IP address and revocation time. | Built | `auth_sessions` columns |
| REQ-AUTH-AUD-002 | Login success, login failure, throttling, refresh, logout, reset request and reset completion must each produce a security event with user (where known), client address, request ID and outcome. | Partial | Only reset completion is recorded (`PASSWORD_RESET_COMPLETED`), without a request ID |
| REQ-AUTH-AUD-003 | Events must never contain passwords, tokens or token digests. | Built | `_record_account_event` writes none; asserted for reset completion by `test_reset_confirm_is_audited_per_tenant_without_secrets` |
| REQ-AUTH-AUD-004 | Profile changes, password changes (including failed attempts) and session revocations must produce a security event. | Built | `PROFILE_UPDATED`, `PASSWORD_CHANGED`, `PASSWORD_CHANGE_FAILED`, `SESSION_REVOKED` in `security_audit_events` |

---

## 12. Tenancy Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-TEN-001 | Identity endpoints must be user-scoped: they act only on the caller and need no `X-Tenant-ID`. | Built | Router has no tenant dependency; exemption `USER_SCOPED` in `scripts/audit/audit_rules.py` |
| REQ-AUTH-TEN-002 | Tokens must carry no tenant or role claim; tenant membership is checked per request. | Built | `create_access_token` payload |
| REQ-AUTH-TEN-003 | Sign-out must remove the persisted tenant selection in the browser. | Planned | `clearTenantState` is never called |

---

## 13. Testing Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-TEST-001 | Unit tests must cover hashing and access-token round trip and rejection cases. | Built | `test_security.py`, `test_security_hardening.py` |
| REQ-AUTH-TEST-002 | HTTP tests must cover throttling and refresh refusal for deactivated users. | Built | `test_security_hardening.py` |
| REQ-AUTH-TEST-003 | HTTP tests against a real database must cover login success, rotation, logout revocation and `/me`. | Planned | Existing tests use a fake session object |
| REQ-AUTH-TEST-004 | Frontend tests must cover login rendering, form validation, the refresh interceptor and sign-out. | Partial | One render test of the login page (`App.test.tsx`) |
| REQ-AUTH-TEST-005 | An end-to-end test must sign in, load a protected page and sign out. | Planned | Playwright specs do not sign in |
| REQ-AUTH-TEST-006 | Tests must cover reset confirmation, password change, profile update and session ownership. | Built | `backend/tests/test_shell_auth_account.py` (SQLite session) |

---

## 14. Documentation Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUTH-DOC-001 | The spec folder must hold the 12 standard files describing target and as-built state. | Built | This folder |
| REQ-AUTH-DOC-002 | Root `SECURITY.md` must list open authentication gaps accurately. | Partial | `SECURITY.md` "Known gaps" states the reset-delivery gap correctly since 2026-10-03 (confirmation built, links never delivered); MFA, refresh-token reuse detection and login / refresh / logout audit events are not listed |
| REQ-AUTH-DOC-003 | `.env.example` must list every authentication setting. | Partial | Throttle settings (`LOGIN_MAX_ATTEMPTS`, `LOGIN_IP_MAX_ATTEMPTS`, `LOGIN_ATTEMPT_WINDOW_SECONDS`, `PASSWORD_RESET_MAX_REQUESTS`, `PASSWORD_RESET_WINDOW_SECONDS`) are absent |

---

## 15. Summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| BE | 12 | 2 | 1 |
| USR | 4 | 0 | 1 |
| DB | 3 | 2 | 2 |
| API | 10 | 1 | 1 |
| FE | 9 | 1 | 2 |
| SEC | 6 | 2 | 2 |
| AUD | 3 | 1 | 0 |
| TEN | 2 | 0 | 1 |
| TEST | 3 | 1 | 2 |
| DOC | 1 | 2 | 0 |

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Functional Requirements

AUTH-FR-001 — Login

The system shall authenticate an eligible user using supported login identifier and password.

AUTH-FR-002 — Generic Credential Failure

Invalid user and invalid password cases shall return a non-enumerating credential failure.

AUTH-FR-003 — Password Hashing

Passwords shall be stored only as secure adaptive hashes.

AUTH-FR-004 — Session Creation

Successful login shall create a server-side authentication session.

AUTH-FR-005 — Access Credential

Successful login shall issue a short-lived access credential.

AUTH-FR-006 — Refresh Credential

Successful login shall issue a longer-lived refresh credential tied to the session.

AUTH-FR-007 — Refresh Rotation

Every successful refresh shall rotate the refresh credential.

AUTH-FR-008 — Refresh Revocation

Revoked or expired refresh credentials shall be rejected.

AUTH-FR-009 — Refresh Reuse Detection

Reuse of a rotated refresh credential shall trigger defensive handling and audit.

AUTH-FR-010 — Current User

The system shall expose an authenticated-current-user endpoint.

AUTH-FR-011 — Logout

Logout shall revoke the current session.

AUTH-FR-012 — Session Listing

An authenticated user shall be able to view active/recent own sessions subject to policy.

AUTH-FR-013 — Session Revocation

An authenticated user shall be able to revoke a selected own session.

AUTH-FR-014 — Revoke All Sessions

An authenticated user shall be able to revoke all sessions according to policy.

AUTH-FR-015 — Forgot Password

The system shall support initiating password reset without account enumeration.

AUTH-FR-016 — Reset Password

The system shall support single-use expiring password-reset tokens.

AUTH-FR-017 — Password Change

Authenticated users shall be able to change password after appropriate verification.

AUTH-FR-018 — Session Revocation After Password Reset

Password reset shall revoke active sessions according to security policy.

AUTH-FR-019 — Failed Login Tracking

Failed login attempts shall be recorded safely.

AUTH-FR-020 — Login Rate Limiting

Login shall be rate limited.

AUTH-FR-021 — Reset Rate Limiting

Forgot/reset flows shall be rate limited.

AUTH-FR-022 — Account Locking

Authentication shall support temporary lockout/backoff behavior.

AUTH-FR-023 — Disabled Accounts

Disabled accounts shall not authenticate.

AUTH-FR-024 — Locked Accounts

Locked accounts shall not authenticate until lock policy permits.

AUTH-FR-025 — Auth Events

Security-relevant authentication events shall be audited.

AUTH-FR-026 — Request Correlation

Authentication events shall include request correlation where available.

AUTH-FR-027 — Frontend Auth Bootstrap

Frontend shall resolve authentication state before rendering protected content.

AUTH-FR-028 — Protected Routes

Protected routes shall redirect unauthenticated users to login.

AUTH-FR-029 — Session Expiry UX

Expired sessions shall transition safely to unauthenticated state.

AUTH-FR-030 — Logout Cleanup

Logout shall clear protected frontend data and state.

AUTH-FR-031 — Return Route

Login may return to a validated internal destination.

AUTH-FR-032 — Future MFA Readiness

Auth architecture shall support future second-factor challenge insertion.

AUTH-FR-033 — Future SSO Readiness

Auth architecture shall support future external identity providers without replacing core session management.

### B.2 Non-Functional Requirements

AUTH-NFR-001 — Security

Authentication must follow current secure authentication practices.

AUTH-NFR-002 — No Plaintext Passwords

Plaintext passwords must never be stored.

AUTH-NFR-003 — No Raw Refresh Token Storage

Raw refresh tokens must never be persisted server-side.

AUTH-NFR-004 — Constant-Time Verification

Credential verification shall use vetted cryptographic library functions.

AUTH-NFR-005 — Configurable Lifetimes

Access, refresh, reset, lockout, and verification lifetimes shall be configurable.

AUTH-NFR-006 — Revocability

Sessions must be server-revocable.

AUTH-NFR-007 — Auditability

Critical auth events must be traceable.

AUTH-NFR-008 — Availability

Auth dependency failures shall return controlled errors.

AUTH-NFR-009 — Privacy

Auth logs shall minimize PII and never record passwords/tokens.

AUTH-NFR-010 — Testability

Auth services must be unit/integration/API testable.

AUTH-NFR-011 — Performance

Authentication lookups and session validation must use appropriate indexes.

AUTH-NFR-012 — Multi-Instance Compatibility

Session/refresh validation must work across multiple backend replicas.

AUTH-NFR-013 — Tenant Neutrality

Authentication shall establish user identity independently from active tenant selection.

AUTH-NFR-014 — Frontend Safety

Protected data must not remain visible after logout/session expiry.

AUTH-NFR-015 — Cross-Platform Development

Authentication development/testing must work in supported local Windows/PowerShell workflow.

### B.3 Required Verification

```text
python -c "import app.main"
alembic upgrade head
pytest
npx tsc --noEmit
```

Configured lint/test/build commands must also pass.

### B.4 Definition of Done

All mandatory requirements above must be implemented, tested, migrated, documented, and verified before PR-002 is considered complete.
