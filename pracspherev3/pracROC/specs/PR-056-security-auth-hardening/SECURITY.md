# PR-056-security-auth-hardening — SECURITY.md

## 1. Purpose

Security view of the hardening batch: the threat model the audit encodes, the authentication and authorization controls as built after the post-audit fixes, the authorization matrix for the routes the batch inspects or hardened, sensitive-data handling, audit recording, and the gaps that remain. Root `SECURITY.md` is the team-maintained policy; this document is consistent with it. Statuses quoted from `docs/audits/pr056-security-auth-hardening.md` are those of the report regenerated 2026-10-03T11:31:19 UTC (`BLOCKED`: 0 Critical, 1 High, 7 Low, 55 Info); the single High is the open `notifications.py` review item in section 10.

---

## 2. Authentication

| Control | As built | Evidence |
|---|---|---|
| Credential storage | bcrypt through passlib `CryptContext`; 72-byte limit enforced in `NewPassword` | `core/security.py`, `schemas/auth.py` |
| Access token | HS256/384/512 JWT, 15 min default, claims `sub iat exp type=access`; decode requires all three and the type | `core/security.py`, `core/config.py` |
| Refresh token | 48-byte URL-safe random, stored as SHA-256 hash, 30 days default, rotated on every refresh, revoked on logout/change/reset/revoke | `services/auth.py`, `api/v1/auth.py` |
| Deactivated account | Rejected by `get_current_user`, `authenticate_user`, `refresh` (session consumed), `password_reset_confirm` | `api/deps.py`, `services/auth.py`, `api/v1/auth.py` |
| Enumeration resistance | Dummy-hash verification for unknown accounts; identical reset-request response; one message for every unusable reset link | `burn_password_verification`, `password_reset_request`, `INVALID_RESET_LINK_DETAIL` |
| Brute force | Per client+email (5/900 s) and per client (50/900 s) on login; per client on reset request and reset confirm (separate counters); per account on change-password; 429 + `Retry-After` | `core/rate_limit.py`, `api/v1/auth.py` |
| Password policy for new passwords | ≥8 chars, ≤72 bytes, upper + lower + digit + special | `schemas/auth.py:validate_password_strength` |
| Configuration | Startup refusal on weak `JWT_SECRET`, default DB/storage credentials, `DEBUG`, wildcard CORS outside local environments; algorithm allow-list everywhere | `core/config.py` |
| MFA / SSO | Not built; `SecurityEffectiveRead.mfa_available = sso_available = False` | `api/v1/settings.py` |

The throttle keys use `request.client.host`; behind a proxy the API must run with `--proxy-headers` and `--forwarded-allow-ips` (root `SECURITY.md`), otherwise every client shares one counter.

---

## 3. Tenant isolation

- Every tenant route depends on `get_tenant_context`; the audit's `TENANT_IDENTITY` rule reports a mutating module without it as `HIGH`. In the current report (2026-10-03T11:31:19 UTC) 51 of 53 mutating modules resolve it; the two exceptions are the verified exemptions.
- `auth.py` is `USER_SCOPED`: every non-public route depends on `get_current_user` and queries filter on `current_user.id` (`list_sessions`, `current_session`, `revoke_session`, `change_password` session revocation). A refresh token belonging to another account cannot spare any session (`AuthSession.user_id == current_user.id` is always in the `UPDATE`).
- `tenants.py` is `USER_SCOPED`: `list_tenants` joins the caller's active memberships; `get_tenant_for_user` and `list_members` call `get_membership` (superuser bypass); `create_tenant` makes the caller `owner`.
- Account-level audit events are written per active tenant membership, so a tenant's security log shows its own members only.
- Cross-tenant references are not relevant to the auth tables; for feature modules the audit does not check SQL scoping, only the presence of the dependency.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| Login, refresh, logout, reset request, reset confirm | None (public); throttled | Same, plus Redis-shared counters |
| `GET/PATCH /auth/me`, change-password, own sessions | Bearer (`get_current_user`) | Same |
| Create tenant | Bearer | Platform policy to decide who may create tenants (today any authenticated user) |
| Read tenant / members by `tenant_id` | Bearer + active membership (superuser bypass) | Same |
| Any mutating route in the 50 guarded feature routers | `X-Tenant-ID` membership + local `require_*_admin` (`membership_role in {owner, admin, superuser}`) | Permission codes via `require_permission` / `require_permission_code` (defined, unused) |
| Reads in feature routers | Tenant membership only | Permission codes |
| Write global `rbac_permissions`, change `system_defined` roles | `is_superuser` (`require_platform_admin`, `require_role_editable`) | Same |
| Change an owner membership | Owner or superuser (`access.py:update_member`) | Same |
| Security audit events, security events, access reviews (`api/v1/security.py`) | `require_security_admin` for writes; membership for reads | Permission codes |
| Tenant security policy, active sessions (`api/v1/settings.py`) | `require_settings_admin` | Same |
| Login history (`api/v1/access.py`) | `_require_access_admin` | Same |
| Own notifications (`api/v1/notifications.py`) | Tenant membership; every query filtered by `own_notifications(context)` to `context.tenant.id` and `context.user.id` | Same; how the audit recognises owner-scoped mutations is an open team decision (reported `HIGH PRIVILEGED_ROUTE` today) |

The 53 `INFO AUTHORIZATION` findings in the report are exactly these `membership_role` guards plus `core/permissions.py`, `core/rbac.py`, `core/tenancy.py`; they are listed for confirmation, not as defects.

---

## 5. Sensitive data and PII

- Never stored in clear: passwords, refresh tokens, reset tokens.
- Never logged: request query strings (`middleware.py` logs the path only); dict keys containing `password secret token authorization cookie api_key` are redacted (`logging.py`); 422 bodies omit the rejected `input`; account events carry no password, hash or token (`_record_account_event` docstring and `before/after` payloads contain `full_name` only).
- Stored PII: `users.email`, `users.full_name`, `auth_sessions.ip_address` / `user_agent`, `security_audit_events.actor_reference` (email), `ip_address`, `user_agent`. The frontend keeps both tokens in browser storage (`pracroc-auth`).
- Transport: `Cache-Control: no-store` on every API response; HSTS outside local environments; `Cross-Origin-Resource-Policy: same-site`.

---

## 6. Audit requirements

| Event | Recorded | Where |
|---|---|---|
| Profile update, password change (success and failed attempt), password reset completed, session revoked | Yes — `security_audit_events`, category `ACCOUNT`, module `AUTH` | `api/v1/auth.py:_record_account_event` |
| Successful login, refresh, logout | No (session rows in `auth_sessions` serve as login history) | Gap |
| Failed login, throttled request | No persistent record; counters in memory | Gap |
| Tenant security policy change | Yes — `SecurityAuditEvent` with before/after | `api/v1/settings.py` (settings module added with migration `0052_settings_tenant_settings.py`, outside this batch) |
| Audit run | Report files committed; `generated_at` in the JSON | `docs/audits/` |

No central audit-log service exists (`backend/app/audit/*` are placeholders); each module writes its own rows.

---

## 7. Input validation

- `LoginRequest.password` 8–200; `Email` type from `schemas/common.py`; `ProfileUpdate` is `extra="forbid"` so email/privilege fields are rejected; `ChangePasswordRequest.refresh_token` ≤512; `PasswordResetConfirm.token` 1–512; `SessionLookup.refresh_token` 1–512.
- `X-Tenant-ID` must parse as UUID (400 otherwise); `X-Request-ID` must match `^[A-Za-z0-9._-]{8,128}$` or is replaced.
- CORS preflight rejects methods and headers outside the explicit lists (asserted by `test_cors_rejects_unlisted_methods_and_headers`).

---

## 8. Module-specific rules

- **Runner regeneration**: `scripts/P056.ps1` overwrites `security_auth_audit.py` with the pre-fix original; regenerate only if the shared-rule wiring is restored afterwards.
- **Exemptions are security decisions**: adding a module to `TENANT_CONTEXT_EXEMPTIONS` needs review (`docs/audits/README.md`); `test_audit_rules.py:test_only_pre_tenant_modules_are_exempt` pins the set.
- **Actor identity**: reviewer/approver/uploader/author ids are stamped from the session; body values are ignored (CHANGELOG; `test_task_review_is_recorded_against_authenticated_user`). Free-text `*_reference` actor fields in security events, release acceptance and AI review are still client-supplied (root `SECURITY.md`).
- **Evidence immutability / AI human review**: not touched by this batch.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Residual |
|---|---|---|
| Credential stuffing / password spraying | Two login counters, constant-time unknown-account path | Per-process counters; no CAPTCHA; no account lockout record |
| Token theft from the browser | Short access token, rotated refresh, server-side revocation, `no-store` | Tokens readable by page script; no HttpOnly cookie option |
| Token forgery | HS* allow-list, strong-secret refusal outside local, `type` and claim requirements | Shared secret; no key rotation procedure |
| Privilege escalation across tenants | Membership verified per request; caller-only permission evaluation; platform-admin guard on global catalog | Role names are free text; permission codes unused by routers |
| Reset-link replay or race | Hash lookup, `FOR UPDATE`, single-use, other links consumed, sessions revoked | Links are not delivered; lifetime is a server setting |
| Information leakage in errors/logs | Fixed 500 body, 422 without input, path-only access log, key redaction | `detail` strings differ between 400 reset failures and other 400s only by message |
| Debug/CORS misconfiguration in production | Startup refusal, explicit CORS lists, docs gated | Operator must set `APP_ENV` correctly; local defaults are permissive by design |
| Regression of guards in new routers | Audit `HIGH` on missing marker/context; PR-060 gate | Whole-file markers; `notifications.py` trips the rule (`HIGH PRIVILEGED_ROUTE` in the 2026-10-03T11:31:19 run) although its mutations are owner-scoped |

---

## 10. Security gaps

1. Throttle counters are per process (`core/rate_limit.py`); Redis store is a placeholder.
2. Tenant security policy (`PUT /settings/security`) is not enforced by the auth layer; `GET /settings/security/effective` reports it honestly.
3. No MFA, SSO, device trust, API keys or IP allow-list enforcement.
4. Login, refresh, logout and failed logins are not audited; no login-attempt table.
5. Tokens in browser storage; no HttpOnly refresh cookie.
6. Reset links are generated but never delivered (no mail provider).
7. `require_permission` / `require_permission_code` exist but no router uses them; authorization is role-name based.
8. Audit rule weaknesses: whole-file guard markers, an `exp` token marker that matches `exception`, credential regex that misses typed defaults, `MEDIUM` never emitted, exit code always 0.
9. Open `HIGH PRIVILEGED_ROUTE` on `notifications.py` (2026-10-03T11:31:19 report, status `BLOCKED`): its four `POST` routes mark only the caller's own notifications, scoped through `own_notifications(context)`, so an admin guard would be wrong, but the text-marker rule cannot see that. Resolving it (an audited owner-scoped exemption, or another control) is a security decision awaiting the team's review; it is neither fixed nor a confirmed vulnerability. The same run added `access.py` and `settings.py` as `LOW PASSWORD` review items and dropped `auth.py`.
10. Root `SECURITY.md` Known gaps matches the code: `api/v1/auth.py:password_reset_confirm` is implemented and covered by `test_shell_auth_account.py`, but reset links are never delivered (gap 6), and invitation acceptance is not implemented.
