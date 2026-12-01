# PR-002-authentication — SECURITY.md

## 1. Purpose

This document defines the security requirements for **PR-002 — Authentication** of **PracROC**.

PR-002 must extend the security baseline established under **PR-001 — Foundation**.

Authentication is a security-critical subsystem. The implementation must protect credentials, sessions, tokens, reset flows, account state, logs, and future tenancy/authorization integration.

This file is consistent with the root [SECURITY.md](../../SECURITY.md), which the team maintains as the statement of current behaviour. Its "Known gaps" (corrected 2026-10-03) says password-reset links are never delivered: `password_reset_confirm` in `backend/app/api/v1/auth.py` redeems a link, but the request endpoint stores only the token hash and no email adapter exists. Earlier that day the root file wrongly listed reset confirmation as not implemented. Where this file says "as built" it was verified against the source on 2026-10-03 by reading, not by running anything. Part B (below) is the team's target design; it recommends Argon2id and, where a cookie carries the refresh token, HttpOnly/Secure cookie settings, whereas the code uses bcrypt and returns the refresh token in the JSON body for storage in browser storage.

---

## 2. Security Objectives

PR-002 must ensure:

- passwords are securely hashed
- plaintext passwords are never stored
- access credentials expire
- refresh credentials are revocable
- refresh credentials are rotated where configured
- refresh credentials are not stored raw where avoidable
- password-reset tokens are single-use
- secrets remain outside source control
- authentication failures are handled safely
- account enumeration is minimized
- authentication events are auditable
- protected APIs enforce backend authentication
- session compromise can be contained
- future tenancy and authorization can extend the design safely

---

## 3. Security Principles

Authentication must follow:

- secure by default
- least privilege
- deny by default
- short-lived access credentials
- revocable long-lived sessions
- one-way credential storage
- explicit expiry
- safe error handling
- no secrets in logs
- backend-enforced authentication
- centralized credential verification
- minimal token claims
- defense in depth

---

## 4. Password Storage

Passwords must never be stored in plaintext.

Required storage:

```text
password_hash
```

As built: bcrypt through passlib (`CryptContext(schemes=["bcrypt"], deprecated="auto")` in `backend/app/core/security.py`), stored in `users.password_hash` (`VARCHAR(255)`). The hash is never part of an API schema: `UserRead` / `CurrentUserRead` expose `id`, `email`, `full_name`, `is_active`, `is_superuser` (and `created_at`) only.

Password policy as built (`NewPassword` in `backend/app/schemas/auth.py`), applied to `ChangePasswordRequest.new_password` and `PasswordResetConfirm.new_password`: 8–200 characters, at most 72 UTF-8 bytes (bcrypt hashes only the first 72 bytes, so longer input is refused rather than silently truncated), at least one upper-case letter, one lower-case letter, one digit and one character that is neither alphanumeric nor whitespace. `LoginRequest.password` keeps only the 8–200 length rule. `backend/scripts/create_admin.py` applies no policy at all and takes the password as a command-line argument, which can remain in shell history.

---

## 5. Authentication As Built

| Control | Implementation |
|---|---|
| Access token | JWT, HMAC-signed with `JWT_SECRET`; claims `sub`, `iat`, `exp`, `type=access`; default lifetime 15 minutes |
| Token validation | Algorithm pinned to the configured one; `exp`, `iat`, `sub` required; any other `type` rejected (`decode_access_token`) |
| Algorithm allow-list | `HS256`, `HS384`, `HS512`; anything else (including `none` and asymmetric names) fails settings validation in every environment |
| Secret strength | Outside local environments the API refuses to start with a placeholder secret or one shorter than 32 characters |
| Refresh token | `secrets.token_urlsafe(48)`; only the SHA-256 digest is stored; default lifetime 30 days |
| Rotation | Each refresh revokes the presented session and issues a new one |
| Revocation | Logout and `POST /auth/sessions/{session_id}/revoke` set `revoked_at`; a password change revokes the caller's other sessions; a completed reset revokes all of the user's sessions; a revoked or expired session cannot refresh |
| Account state | `is_active` is checked on login, on refresh, on reset confirmation and on every authenticated request |
| Enumeration | One 401 message for unknown, wrong-password and inactive; dummy bcrypt verification for unknown and inactive accounts; neutral reset-request response; one 400 message for every unusable reset link; 404 for another user's session |
| Reset token | Same construction as refresh tokens; lifetime 30 minutes; row locked (`with_for_update`) and `used_at` set on redemption; the user's other unused tokens retired |
| Throttling | Failed logins: 5 per client and email, 50 per client, per 900 seconds; wrong current passwords: 5 per user per 900 seconds; reset requests and reset confirmations: 5 each per client per 900 seconds (separate counters); 429 with `Retry-After` |
| Transport headers | `Cache-Control: no-store` on API responses; HSTS outside local environments; `/docs` and `/openapi.json` only locally |

An access token is self-contained: it is not linked to a session row, so it remains valid until `exp` after logout, session revocation, password change or reset. Deactivating the user does take effect immediately because the user row is loaded on every request.

---

## 6. Tenant Isolation

Identity is platform-wide. The three tables have no `tenant_id`, and the eleven routes take no `X-Tenant-ID`.

- `login`, `refresh`, `logout` and the reset routes act only on the account or session identified by the secret the caller presents.
- `me`, `update_me` and `change_password` act only on the caller.
- `list_sessions`, `current_session` and `revoke_session` filter on `user_id == current_user.id`; another user's session ID or refresh token answers 404. `change_password` revokes only the caller's sessions even when given another account's refresh token (covered by `test_another_accounts_refresh_token_spares_no_session`).
- No route lists users, so there is no cross-tenant read surface in this module.
- Account events are written into the tenant-scoped `security_audit_events` table once per active membership of the user, so each tenant sees only events of its own members.
- Tokens carry no tenant or role claim; `backend/app/core/tenancy.py:get_tenant_context` re-verifies membership on each tenant request, so a token cannot be replayed to reach a tenant the user has left.
- `scripts/audit/audit_rules.py` records this as the `USER_SCOPED` exemption for `auth.py` with the five public routes named explicitly; a new route added here without `get_current_user` is reported by that audit.

Frontend caveat: the active tenant persists in `localStorage` (`pracroc-tenant`) across sign-out. The server still enforces membership, so this is a privacy and correctness issue on shared browsers rather than an isolation break.

---

## 7. Authorization Matrix

| Action | Required as built | Target |
|---|---|---|
| Log in | Valid credentials, active user, not throttled | Same, plus MFA when enrolled |
| Refresh | Possession of an active refresh token; active user | Same, plus family revocation on reuse |
| Log out | Possession of the refresh token (no access token needed) | Same |
| Read own profile (`GET /me`) | Valid access token | Same |
| Change own name (`PATCH /me`) | Valid access token; `full_name` only | Same |
| Change own password | Valid access token, current password, not throttled | Same, plus MFA step-up when enrolled |
| List, identify or revoke own sessions | Valid access token; own sessions only | Same, plus revoke-all |
| Request password reset | None; throttled per client | Same, plus per-account throttle |
| Confirm password reset | Possession of an unused, unexpired reset token for an active user; throttled per client | Same, once tokens are delivered |
| Create the first administrator | Shell access to the server and database (`create_admin.py`) | Same, with password policy and without the password on the command line |
| Deactivate a user | Not available through the API | Platform administrator or tenant owner (PR-004) |

---

## 8. Sensitive Data and PII

| Data | Where | Handling |
|---|---|---|
| Password | Request body only | Never stored or logged; dropped from validation errors |
| Password hash | `users.password_hash` | Never serialised; never written to audit events |
| Refresh / reset token | Response body (refresh) or nowhere (reset) | Only digests stored; never written to audit events |
| Access token | Response body, `Authorization` header | Not stored server-side |
| Email, full name | `users`; email also as `actor_reference` in `security_audit_events`; old and new name in `before_json` / `after_json` of `PROFILE_UPDATED` | Returned only to the account holder by this module |
| IP address, user agent | `auth_sessions`; copied into `security_audit_events` for account events | Stored indefinitely; no retention rule yet |

Logging: `backend/app/core/logging.py` redacts context keys containing `password`, `secret`, `token`, `authorization`, `cookie` or `api_key`. The access log records the path without the query string. The account-event log line carries only `user_id`, `event_type` and `outcome`.

Browser: tokens are kept in `localStorage` or `sessionStorage` under `pracroc-auth` and are readable by any script running in the page (listed under "Known gaps" in the root `SECURITY.md`). The reset token travels in the URL hash (`#reset-password?token=…`), which is not sent to the server in requests but stays in browser history.

---

## 9. Audit Requirements

Target: every login success, login failure, throttle block, refresh, logout, reset request, reset completion, password change and session revocation is recorded with user ID where known, client address, user agent, request ID, time and outcome — and never with a password, token or digest.

As built (partial): `_record_account_event` records `PROFILE_UPDATED`, `PASSWORD_CHANGE_FAILED`, `PASSWORD_CHANGED`, `SESSION_REVOKED` and `PASSWORD_RESET_COMPLETED` into `security_audit_events` with actor email, client address, user agent, target user and outcome; `request_reference` is not filled. Nothing is recorded for login, refresh, logout, reset requests or throttle blocks, and a user with no active tenant membership produces no event row. `test_reset_confirm_is_audited_per_tenant_without_secrets` asserts by reading that no event column contains the raw token, new password or hash.

---

## 10. Input Validation

- Bodies are Pydantic models; unknown or malformed input yields 422 before any handler logic. `ProfileUpdate` forbids extra fields.
- Email is trimmed, lower-cased and pattern-checked, which also normalises the throttle key.
- The 422 body contains `type`, `loc` and `msg` only; Pydantic's `input` echo is removed centrally.
- `token`, `SessionLookup.refresh_token` and `ChangePasswordRequest.refresh_token` are capped at 512 characters. `RefreshRequest.refresh_token` and `LogoutRequest.refresh_token` have no length bound; they are hashed before use, so an oversized value costs one SHA-256 and a failed lookup.
- `user_agent` is stored in `auth_sessions` as received in a `VARCHAR(500)` column without truncation in code; a longer header would be rejected by the database rather than by validation. The account-event writer truncates it to 500.
- `Authorization` is split on the first space; anything that fails decoding becomes 401.

---

## 11. Threats and Mitigations

| Threat | Mitigation as built | Residual risk |
|---|---|---|
| Online password guessing | Per client-and-email and per-client throttles | In-memory counters: reset on restart, multiplied by worker count; distributed guessing against one account from many addresses is not limited |
| Account lockout by an attacker | Throttle key includes the client address, so one client cannot lock an account for others | Clients behind one NAT or an untrusted proxy share an address; the password-change limiter is per user, but needs a valid access token |
| Password guessing with a stolen access token | Password change needs the current password, throttled per user, failures audited | — |
| User enumeration | Uniform 401, dummy hash, neutral reset response, uniform reset-confirm 400 | — |
| Token forgery | HMAC signature, algorithm allow-list, startup secret checks | A leaked `JWT_SECRET` forges any user; no key rotation mechanism (`kid`) |
| Token type confusion | `type=access` enforced | — |
| Stolen refresh token | Stored hashed, rotated on use, revocable by logout, by the user from the profile page, by password change or reset | No reuse detection: the thief and the user can alternate until one revokes; 30-day lifetime |
| Stolen access token | 15-minute lifetime | Not revocable before expiry |
| Database disclosure | Only bcrypt hashes and SHA-256 digests of high-entropy tokens | IP addresses and user agents are exposed |
| Cross-site scripting | Not addressed in this module | Tokens in web storage can be exfiltrated |
| Cross-site request forgery | Bearer header, not cookies; CORS restricted to configured origins | — |
| Reset-flow abuse | Per-client throttles on request and confirm; tokens hashed, time-limited, single-use, row-locked | Several live tokens per user until one is used; no delivery channel yet |
| Spoofed client address | `request.client.host` only | Depends on the reverse proxy and uvicorn `--proxy-headers` / `--forwarded-allow-ips` being configured as the root `SECURITY.md` instructs |

---

## 12. Security Gaps

1. Reset tokens are never delivered, so the built confirmation path cannot be used by a real user.
2. No events for login, refresh, logout, reset requests or throttle blocks; account events are lost for users without an active membership (section 9).
3. No refresh-token reuse detection or session family revocation.
4. No revoke-all endpoint; access tokens remain valid until expiry after any revocation.
5. Throttle state is per process; `backend/app/core/redis.py` is a placeholder.
6. No per-account login throttle independent of the client address.
7. No MFA.
8. The bootstrap script enforces no password policy and reads the password from the command line.
9. Tokens are stored in script-readable browser storage.
10. 401 responses omit `WWW-Authenticate`; OpenAPI declares no security scheme.
11. No retention rule or purge for sessions, reset tokens, IP addresses and user agents.
12. No signing-key rotation procedure.
13. Root `SECURITY.md` "Known gaps" now states the reset-delivery gap correctly (2026-10-03) but does not list MFA, refresh-token reuse detection or login / refresh / logout audit events (team-maintained; not edited here).

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Purpose

This document defines authentication-specific security requirements for PR-002.

### B.2 Threat Model

PR-002 must address:

- password guessing
- credential stuffing
- account enumeration
- stolen access tokens
- stolen refresh tokens
- token replay
- session fixation
- session theft
- reset-token theft
- reset abuse
- brute-force reset attempts
- open redirects
- CSRF in cookie mode
- XSS-assisted token theft
- timing leakage
- weak password hashing
- excessive session lifetime

### B.3 Password Storage

Passwords must use:

Argon2id

or another explicitly approved adaptive password hash.

Never use:

- MD5
- SHA-1
- plain SHA-256
- reversible encryption
- plaintext

for password storage.

### B.4 Password Hash Upgrade

Hash parameters must be upgradeable.

Rehash after successful authentication when existing hash parameters are below current policy.

### B.5 Password Length

Enforce configurable minimum and maximum.

Maximum protects hashing service against abusive oversized input while still allowing password-manager generated passwords/passphrases.

### B.6 Password Managers

Frontend must permit paste and password-manager autofill.

Do not disable password managers.

### B.7 Account Enumeration

Login and forgot-password flows must avoid revealing account existence.

### B.8 Rate Limiting

Apply layered limits by:

- source IP
- identifier fingerprint
- user when known

Use bounded windows/backoff.

### B.9 Lockout

Prefer temporary lock/backoff over easy permanent denial-of-service.

### B.10 Access Tokens

Access tokens must:

- have short TTL
- use strong signature validation
- validate issuer/audience
- reject expired token
- reject wrong token type
- include session ID
- avoid sensitive profile data

### B.11 Refresh Tokens

Refresh tokens must:

- be high entropy
- be transmitted only over HTTPS
- be stored hashed server-side
- be rotated
- be single-use after rotation
- be revocable

### B.12 Refresh Replay

Reuse of rotated token should be considered suspicious.

Revoke token family/session according to policy and emit security event.

### B.13 Cookies

If refresh token uses cookie:

- HttpOnly
- Secure
- SameSite
- restricted Path
- explicit expiry

must be configured.

### B.14 CSRF

Cookie-authenticated mutation endpoints require CSRF mitigation according to chosen cookie architecture.

### B.15 Session Fixation

Always create a new session identifier after successful login.

Never reuse a pre-authenticated session as authenticated session without rotation.

### B.16 Session Revocation

Revocation must be server-side and effective across application replicas.

### B.17 Session Metadata

Store only necessary device/IP metadata.

Avoid treating IP/user-agent as secure identity.

### B.18 Password Reset Tokens

Reset tokens must:

- use secure randomness
- be single-use
- be hashed at rest
- expire quickly
- be invalidated after use

### B.19 Forgot-Password Abuse

Rate limit by IP and identifier fingerprint.

Do not allow unlimited reset-email generation.

### B.20 Password Reset Completion

On successful reset:

- invalidate token
- update password
- revoke sessions according to policy
- record event
- optionally notify user of password change

### B.21 Open Redirect

Return URL after login must be validated.

Reject external/unapproved URLs.

### B.22 Logging

Never log:

- password
- access token
- refresh token
- reset token
- verification token
- Authorization header
- session cookie

### B.23 Error Responses

Do not expose:

- hash format details
- account-existence details
- token DB lookup details
- cryptographic errors
- stack traces

### B.24 Auth Events

Record security events with:

- user_id if known
- session_id if applicable
- request_id
- source_ip
- user_agent
- event type
- timestamp

### B.25 Multi-Tenant Boundary

Authentication identifies platform user.

Tenant selection/access must be separately authorized by PR-003.

Do not trust tenant claims embedded permanently in login state.

### B.26 Sensitive Actions

Future high-risk actions may require recent authentication.

Architecture should support:

```text
auth_time
```

or session reauthentication checks.

### B.27 MFA Readiness

Architecture must allow auth flow to become:

```text
password verified
→ second factor required
→ full session issued
```

without issuing a fully privileged session before second factor completion.

### B.28 SSO Readiness

External identity providers must map to internal user identity and still create/manage PracROC sessions.

### B.29 Secret Keys

Signing/encryption keys must:

- come from secure configuration
- be strong
- support rotation
- never be in frontend
- never be logged

### B.30 Security Tests

Required:

- bad password
- nonexistent account
- enumeration-safe responses
- rate limiting
- locked account
- disabled account
- expired access token
- invalid signature
- wrong issuer/audience
- revoked session
- expired refresh
- rotated token replay
- reset token reuse
- reset expiry
- open redirect rejection
- logout revocation
- secret leakage check

### B.31 Definition of Done

PR-002 security is complete when password, token, session, reset, rate-limit, enumeration, replay, logging, redirect, and revocation protections are implemented and verified with automated tests.
