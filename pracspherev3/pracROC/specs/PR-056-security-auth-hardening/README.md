# PR-056-security-auth-hardening — README.md

## Overview

**PR-056 — Security & Authentication Hardening** is a hardening batch, not a feature batch. It adds no model, migration, router or page. It adds a static security audit runner (`scripts/audit/security_auth_audit.py`) that inventories the authentication and authorization source of the backend, scans it for a fixed set of weak patterns, and writes a JSON and a Markdown report under `docs/audits/`. It also adds two focused regression tests and is the batch under which the security fixes recorded in root `SECURITY.md` and `CHANGELOG.md` were made (configuration refusal outside local environments, access-token claim checks, login and password-reset throttling, caller-scoped permission checks, platform-admin guard on the RBAC catalog, actor stamping from the session, explicit CORS lists and security headers).

The audit is a source-level review of `backend/app`. Its result is evidence that the source was inspected against the rules in this folder; it is not proof of production readiness and it does not scan the frontend. The current report (`docs/audits/pr056-security-auth-hardening.md`, regenerated 2026-10-03T11:31:19 UTC against the current tree; not yet committed to git) has overall status **BLOCKED** with 0 Critical, 1 High, 0 Medium, 7 Low and 55 Info findings over 53 mutating API modules (290 mutating routes). The single High is `PRIVILEGED_ROUTE` on `backend/app/api/v1/notifications.py`; it is an open review decision, not a confirmed vulnerability (Known Gaps 1). The previous report (2026-10-02T19:23:27 UTC) was PASS_WITH_REVIEW with 0 High, 6 Low and 53 Info over 50 modules.

---

## Specification ID

```text
PR-056
```

Module code used in requirement IDs: `SAH`.

---

## Status

Status values: `Built` (present in the working tree), `Partial` (present but incomplete against this spec), `Planned` (not present).

| Area | Status | Evidence |
|---|---|---|
| Audit runner with six scans and report writer | Built | `scripts/audit/security_auth_audit.py` (495 lines) |
| Syntax-tree tenant-context exemption rules shared with PR-052/054/055/057 | Built | `scripts/audit/audit_rules.py` (`TENANT_CONTEXT_EXEMPTIONS`, `tenant_context_violations`) |
| JSON and Markdown reports | Built | `docs/audits/pr056-security-auth-hardening.json`, `.md`, `docs/audits/PR056-README.md` |
| Generator with verification checks | Built | `scripts/P056.ps1` (tsc, corruption scan, import, alembic, pytest, audit, report existence) |
| Focused regression tests written by the batch | Built | `backend/tests/test_security_auth_hardening.py`, `backend/tests/test_privileged_route_guards.py` |
| Behavioural security tests added with the post-audit fixes | Built | `backend/tests/test_security_hardening.py` (26 test functions, two of them parametrised over 7 and 3 cases) |
| Configuration hardening (refuse weak `JWT_SECRET`, default credentials, `DEBUG`, wildcard CORS; JWT algorithm allow-list) | Built | `backend/app/core/config.py` |
| Access-token claim enforcement (`exp`, `iat`, `sub`, `type=access`) | Built | `backend/app/core/security.py:decode_access_token` |
| Login / password-reset / password-change throttling | Built | `backend/app/core/rate_limit.py`, `backend/app/api/v1/auth.py` |
| Security headers, `Cache-Control: no-store`, HSTS outside local, explicit CORS lists, docs only in local | Built | `backend/app/main.py` |
| Caller-scoped permission evaluation | Built | `backend/app/core/permissions.py`, `backend/app/core/rbac.py` |
| Platform-admin guard on the global RBAC catalog; owner-membership protection | Built | `backend/app/api/v1/rbac.py:require_platform_admin`, `backend/app/api/v1/access.py:update_member` |
| Distributed (Redis) throttle counters | Planned | `backend/app/core/redis.py` is a 2-line placeholder; counters are in process memory |
| Tenant security policy enforcement (password complexity level, expiry, idle timeout, concurrent sessions, IP allow-list) | Partial | Stored by `backend/app/api/v1/settings.py`; `GET /settings/security/effective` reports every one of these as not enforced |
| MFA / SSO | Planned | `mfa_available=False`, `sso_available=False` in `SecurityEffectiveRead`; no model, endpoint or page |
| Security Settings and Login History pages | Planned | `frontend/src/pages/settings/SecuritySettingsPage.tsx`, `frontend/src/pages/security/LoginHistoryPage.tsx` render `PendingScreen` |

---

## Scope

- Inventory of authentication / security source files in `backend/app/core` and `backend/app/api/v1` with tenant-context, membership, token and password markers.
- Privileged-route guard review of every `backend/app/api/v1/*.py` module that declares a `POST`, `PUT`, `PATCH` or `DELETE` route.
- Tenant-aware identity boundary review, including the verified exemptions for `auth.py` and `tenants.py`.
- Secret / credential, weak-hash, `debug=True` and wildcard-CORS pattern scan over `backend/app/**/*.py`.
- Token-creation-without-expiry scan and weak password-hash primitive scan.
- Owner / admin / superuser bypass inventory (reported as Info for human confirmation).
- Severity roll-up, overall status, JSON and Markdown report generation.
- Focused regression tests that pin the runner and the guard markers of the PR-047 to PR-051 routers.
- Frontend TypeScript compile and corruption scan as generator verification steps.

## Out of Scope

- Runtime penetration testing, dependency vulnerability scanning (no `pip-audit` / `npm audit` step), secret scanning of git history, container or infrastructure review.
- Frontend source security review (the Python runner reads `backend/app` only).
- New authentication features: MFA, SSO, device trust, API keys, tenant IP allow-list enforcement. These remain target items of PR-002, PR-047 and PR-048.
- Schema changes. PR-056 ships no migration.

---

## Dependencies

Upstream (what the audit inspects and what the fixes changed):

- PR-001-foundation — `core/config.py`, `core/exceptions.py`, `core/middleware.py`, `main.py`.
- PR-002-authentication — `core/security.py`, `services/auth.py`, `api/v1/auth.py`, `api/deps.py`.
- PR-003-tenancy — `core/tenancy.py`, `api/v1/tenants.py`, `repositories/tenants.py`.
- PR-004-users-access — `core/permissions.py`, `api/v1/access.py`.
- PR-047-enterprise-rbac — `core/rbac.py`, `api/v1/rbac.py`.
- PR-048-audit-security — `api/v1/security.py`, `models/security_audit_event.py`.
- PR-052-enterprise-audit — introduced `scripts/audit/` and `docs/audits/`; `audit_rules.py` is shared.

Downstream:

- PR-060-final-release-gate — `scripts/audit/final_release_gate.py` lists `pr056-security-auth-hardening.json` in `REQUIRED_AUDITS` and fails closed if it is missing or malformed.
- `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` — item "PR-056 security/auth audit reviewed".

---

## As-Built Implementation Map

| Artefact | Path |
|---|---|
| Audit runner | `scripts/audit/security_auth_audit.py` |
| Shared syntax-tree rules | `scripts/audit/audit_rules.py` |
| Generator (original file set and verification checks) | `scripts/P056.ps1` |
| JSON report | `docs/audits/pr056-security-auth-hardening.json` |
| Markdown report | `docs/audits/pr056-security-auth-hardening.md` |
| Evidence note | `docs/audits/PR056-README.md` |
| Shared audit context | `docs/audits/README.md` |
| Batch tests | `backend/tests/test_security_auth_hardening.py`, `backend/tests/test_privileged_route_guards.py` |
| Fix-verification tests | `backend/tests/test_security_hardening.py`, `backend/tests/test_audit_rules.py` |
| Hardened configuration | `backend/app/core/config.py` |
| Token and password primitives | `backend/app/core/security.py` |
| Throttle | `backend/app/core/rate_limit.py` |
| Identity and tenancy dependencies | `backend/app/api/deps.py`, `backend/app/core/tenancy.py` |
| Permission checks | `backend/app/core/permissions.py`, `backend/app/core/rbac.py` |
| Auth router | `backend/app/api/v1/auth.py` |
| Models touched by the auth paths (owned by PR-002/003/048) | `backend/app/models/user.py`, `auth_session.py`, `password_reset.py`, `tenant_membership.py`, `security_audit_event.py` |
| Migration | None (see MIGRATION.md) |
| Frontend auth surface (owned by PR-002, reviewed here) | `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/auth/*.tsx`, `frontend/src/store/authStore.ts`, `frontend/src/api/client.ts`, `frontend/src/api/auth.ts`, `frontend/src/routes/ProtectedRoute.tsx` |
| Frontend security pages | `frontend/src/pages/security/*.tsx`, `frontend/src/pages/settings/SecuritySettingsPage.tsx`, `frontend/src/pages/shell/UserProfilePage.tsx` |

---

## Known Gaps

Remediation backlog derived from the current report (2026-10-03T11:31:19 UTC), the rule set and the working tree on 2026-10-03.

1. **Open HIGH `PRIVILEGED_ROUTE` on `notifications.py` (awaiting team security review).** The 2026-10-03T11:31:19 report inventories 53 mutating API modules (`document_templates.py`, `notifications.py`, `settings.py` were added after 2026-10-02) and reports `notifications.py` as "Mutating API module has no obvious authorization guard marker", which sets the PR-056 status, and therefore the PR-060 gate, to `BLOCKED`. The module's four `POST` routes (`/notifications/read-all`, `/read`, `/{notification_id}/read`, `/{notification_id}/unread`) only mark the caller's own notifications: every query is filtered through `own_notifications(context)` on `context.tenant.id` and `context.user.id`, so an admin guard would be wrong. The text-marker rule (`guard_markers` in `scan_route_guards`) cannot see that scoping. How to resolve it (an audited owner-scoped exemption in `audit_rules.py`, or another control) is a security decision for the team; until then the finding stays open. It is not fixed and it is not a confirmed vulnerability.
2. **Seven Low `PASSWORD` findings are open.** `core/config.py`, `core/exceptions.py`, `core/logging.py`, `models/password_reset.py`, `models/__init__.py`, `api/v1/access.py`, `api/v1/settings.py` mention "password" without a hash-primitive marker. All seven are review items, not defects: the files redact, validate, store hashes or configure policy. `api/v1/auth.py` imports `hash_password` / `verify_password` and dropped out of this list in the 2026-10-03 run.
3. **Marker heuristics are weak.** `scan_route_guards` and `scan_privileged_bypasses` match substrings in the whole file, not per route. A module with one guarded and ten unguarded mutations satisfies the rule. `scan_token_expiry` accepts the substring `exp`, which also matches `exception` and `expected`, so the `TOKEN` rule is unlikely to fire on a real file. Only the tenant-context exemptions use the syntax tree (`audit_rules.py`).
4. **Throttle counters are per process.** `AttemptLimiter` state lives in memory; with several uvicorn workers the effective limit is multiplied. `backend/app/core/redis.py` is a placeholder. Documented in `SECURITY.md`; no code.
5. **Stored tenant security policy is not enforced.** `PUT /settings/security` persists password complexity level, expiry, reuse prevention, idle timeout, concurrent-session limit and IP allow-list; `GET /settings/security/effective` returns `False` for every corresponding `*_enforced` flag. The authentication layer applies only the fixed policy in `backend/app/schemas/auth.py`.
6. **No MFA, SSO, device trust or API keys.** The `0.2 mfa-otp.png` and `24.4 security-settings.png` mock screens have no backend or page.
7. **Frontend token storage.** Tokens persist in `localStorage` (or `sessionStorage` when "remember me" is off) under `pracroc-auth`; page script can read them. `LoginPage.tsx` shows "Invalid email or password." for every failure, including HTTP 429, so a throttled user is not told to wait.
8. **Audit-run tests are static.** `test_security_auth_hardening.py` and `test_privileged_route_guards.py` assert file existence and marker strings; they never run the audit or assert on the report. `scripts/P056.ps1` runs only those two files, not `test_security_hardening.py`.
9. **Password-reset links are never delivered.** `api/v1/auth.py:password_reset_confirm` is implemented and tested (`backend/tests/test_shell_auth_account.py`), but `password_reset_request` stores only the token hash and no email adapter exists, so no user can receive a link. Root `SECURITY.md` Known gaps states this, together with the unimplemented invitation acceptance.
10. **Security Settings and Login History pages are placeholders** although their APIs (`/settings/security*`, `/access/login-history`) and client functions (`frontend/src/api/settings.ts`, `frontend/src/api/access.ts`) exist.

---

## Mock Screens

The batch adds no screen. The screens that the audited authentication surface must eventually match:

| Screen | Image | Prompt | As built |
|---|---|---|---|
| Login | `specs/mockscreens/01-global-shell/0.1 login.png` | `specs/mockscreens/prompts/01-global-shell/login.md` | Wired (`frontend/src/pages/LoginPage.tsx`) |
| MFA OTP | `specs/mockscreens/01-global-shell/0.2 mfa-otp.png` | `specs/mockscreens/prompts/01-global-shell/mfa-otp.md` | Planned (no page) |
| Forgot password | `specs/mockscreens/01-global-shell/0.3 forgot-password.png` | `specs/mockscreens/prompts/01-global-shell/forgot-password.md` | Wired (`frontend/src/pages/auth/ForgotPasswordPage.tsx`) |
| Reset password | `specs/mockscreens/01-global-shell/0.4  reset-password.png` | `specs/mockscreens/prompts/01-global-shell/reset-password.md` | Wired (`frontend/src/pages/auth/ResetPasswordPage.tsx`) |
| User profile (sessions, change password) | `specs/mockscreens/01-global-shell/1.10 user-profile.png` | `specs/mockscreens/prompts/01-global-shell/user-profile.md` | Wired (`frontend/src/pages/shell/UserProfilePage.tsx`) |
| Login history | `specs/mockscreens/23-users-access/23.2 login-history.png` | `specs/mockscreens/prompts/23-users-access/login-history.md` | `PendingScreen` |
| Security settings | `specs/mockscreens/24-settings/24.4 security-settings.png` | `specs/mockscreens/prompts/24-settings/security-settings.md` | `PendingScreen` |

---

## Document Index

| File | Content |
|---|---|
| `README.md` | This overview, status, gaps and map |
| `SPEC.md` | Specification: objectives, audit categories and rules, flow, platform-rule compliance, definition of done |
| `REQUIREMENTS.md` | `REQ-SAH-*` requirements with traceability |
| `ACCEPTANCE.md` | Acceptance criteria, verification commands, sign-off table (not accepted) |
| `API.md` | No new endpoints; the API surface the audit inspects and the hardened auth routes |
| `DATABASE.md` | No schema change; tables the hardened auth paths read and write |
| `FRONTEND.md` | Generator frontend checks; auth and security screens as built |
| `BACKEND.md` | Runner layout, every scan function, severity logic, hardened backend modules |
| `SECURITY.md` | Threat model, authorization matrix, controls as built, gaps |
| `TESTING.md` | Test inventory, coverage gaps, commands |
| `MIGRATION.md` | No migration; why |
| `CHECKLIST.md` | Implementation checklist with static-verification ticks |

---

## Related Documentation

- Root [`SECURITY.md`](../../SECURITY.md) — current security behaviour and known gaps (team-maintained).
- Root [`CHANGELOG.md`](../../CHANGELOG.md) — "Unreleased / Security" entries made after the first audit run.
- [`docs/audits/README.md`](../../docs/audits/README.md) — shared audit rules and tenant-context exemptions.
- [`docs/audits/pr056-security-auth-hardening.md`](../../docs/audits/pr056-security-auth-hardening.md) — the committed report; [`docs/audits/PR056-README.md`](../../docs/audits/PR056-README.md).
- [`docs/security/authentication.md`](../../docs/security/authentication.md), [`docs/security/authorization.md`](../../docs/security/authorization.md), [`docs/security/session-management.md`](../../docs/security/session-management.md), [`docs/security/security-model.md`](../../docs/security/security-model.md).
- [`docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md`](../../docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md).
- [PR-002-authentication](../PR-002-authentication/README.md), [PR-003-tenancy](../PR-003-tenancy/README.md), [PR-004-users-access](../PR-004-users-access/README.md), [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md), [PR-048-audit-security](../PR-048-audit-security/README.md), [PR-052-enterprise-audit](../PR-052-enterprise-audit/README.md), [PR-060-final-release-gate](../PR-060-final-release-gate/README.md).
- Root [`DESIGN.md`](../../DESIGN.md) for the look and feel of the auth and security screens.
