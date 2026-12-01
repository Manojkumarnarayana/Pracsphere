# Security Model

This document is the entry point to PracROC security for engineers, reviewers and the people who will operate the platform. It summarises the threat model, trust boundaries and protected assets, and maps each layer of control to what is built in the working tree and what the specifications still require. The root [SECURITY.md](../../SECURITY.md) is the team-maintained policy summary; this document goes deeper and does not replace it. Topic detail lives in the sibling documents listed under Related.

---

## Threat model summary

PracROC is a multi-tenant SaaS platform. Each tenant is a CA / CS practice or a corporate secretarial team that holds statutory records for many client companies and LLPs. The main threats are:

| Threat | Example | Primary control (as built) |
|---|---|---|
| Cross-tenant data access | A member of tenant A reads tenant B's directors or filings | `X-Tenant-ID` resolved by `get_tenant_context` with a server-side active-membership check; every query filters on `tenant_id` |
| Privilege escalation inside a tenant | A `member` edits statutory registers or re-roles the owner | Local `require_*_admin` role checks; owner-protection rule in `backend/app/api/v1/access.py` |
| Account takeover | Password spraying, stolen refresh token | bcrypt, failed-login throttling, hashed and rotated refresh tokens, session revocation |
| Token theft in the browser | XSS reads tokens from web storage | Not mitigated: tokens live in `localStorage` / `sessionStorage` (known gap) |
| Tampering with statutory evidence | Overwriting an uploaded SRN challan or signed form | Documents use fresh object keys per version; no central immutability guarantee yet |
| Insecure deployment | Default secrets, debug mode, wildcard CORS | `Settings._validate_security_settings` refuses to start outside local environments |
| Malicious uploads | Malware or active content in a document | 25 MB size limit only; no scanning or type validation (gap) |
| Audit repudiation | A user denies a change; audit rows edited | Per-module history tables and `security_audit_events`; no tamper-evidence (gap) |
| AI-derived data entering statutory records unreviewed | Extracted director data written straight into masters | Review endpoints record reviewer and history; see the AI specs |

---

## Trust boundaries

```text
 Browser (React SPA, tokens in web storage)
   |  HTTPS terminated at a reverse proxy (assumed, not in repo)
   v
 Reverse proxy  ---- sets client address; must forward to uvicorn with --proxy-headers
   |
   v
 FastAPI app (backend/app/main.py)
   - CORSMiddleware (explicit origins/methods/headers)
   - security-headers middleware (nosniff, DENY framing, no-store, HSTS outside local)
   - RequestContextMiddleware (X-Request-ID, access log)
   - get_current_user  -> Bearer JWT, user active
   - get_tenant_context -> X-Tenant-ID + active membership
   - router-level role checks
   |                     |                          |
   v                     v                          v
 PostgreSQL         MinIO / S3 bucket           Redis (health probe only; holds no state)
 (127.0.0.1:5436)   (127.0.0.1:9010)            (127.0.0.1:6390)
```

Boundaries that matter:

1. **Browser to API.** Everything from the client is untrusted, including actor fields. SECURITY.md states actor fields are taken from the session; free-text `*_reference` fields in a few modules are still client-supplied.
2. **Authenticated user to tenant.** Authentication proves identity only. Tenant access is decided per request by `backend/app/core/tenancy.py`.
3. **Tenant to platform.** `users.is_superuser` crosses tenant boundaries (membership bypass, writes to the global `rbac_permissions` catalog).
4. **API to data stores.** Compose files publish ports on `127.0.0.1` only; the API uses one database role and one storage key for all tenants.
5. **API to external systems** (MCA, AI, email). Not built: `backend/app/integrations/**` and `backend/app/ai/*` are placeholders. Integration rows store only a `credential_reference`, and responses mask it.

---

## Protected assets

| Asset | Where it lives (as built) | Sensitivity |
|---|---|---|
| Credentials | `users.password_hash` (bcrypt); `auth_sessions.refresh_token_hash`, `password_reset_tokens.token_hash`, `invitations.token_hash` (SHA-256) | Critical |
| Signing secret | `JWT_SECRET` environment variable | Critical |
| Infrastructure secrets | `DATABASE_URL`, `STORAGE_ACCESS_KEY` / `STORAGE_SECRET_KEY`, compose passwords | Critical |
| Statutory data | Company, LLP, director, shareholder, register, filing tables (`tenant_id` on each) | High: legal record |
| PII | Director and DSC holder PAN / DIN (`dsc_certificates.pan`, `dsc_certificates.din`), emails, addresses | High |
| DSC metadata | `dsc_certificates` (serial, token serial, custodian, storage location), `dsc_usage_logs` | High: custody record; no private keys or PINs are stored |
| Filing evidence | `documents` / `document_versions` rows plus objects under `tenants/<tenant_id>/documents/...` | High: must never be overwritten |
| Audit trail | `security_audit_events`, `security_events`, 36 `*_history` tables | High |

---

## Layered controls: built versus target

| Layer | Current implementation | Target | Status |
|---|---|---|---|
| Configuration | Start-up refusal on weak `JWT_SECRET`, default DB/storage credentials, `DEBUG`, wildcard CORS; JWT algorithm allow-list | Secrets from a managed secret store; rotation | Partial |
| Transport | HSTS header outside local environments; TLS assumed at proxy | Documented TLS profile, TLS to Postgres and object store | Partial |
| Authentication | Password + JWT access token (15 min) + opaque refresh token (30 days) | MFA, SSO, server-side session binding | Partial |
| Session | Hashed, rotated refresh sessions; self-service revoke; revoke-all on password change/reset | Reuse detection, idle timeout, HttpOnly cookie storage | Partial |
| Tenant isolation | Header + membership check; `tenant_id` filters; tenant-isolation tests | Database row-level security as defence in depth | Partial |
| Authorization | Role checks (`owner`/`admin`/`superuser`) in each router | One permission-code model enforced everywhere and reflected in the UI | Partial |
| Data protection | Hashing only; log-key redaction; error bodies drop rejected input | Encryption at rest, field-level protection for PAN | Planned |
| Files | Size limit, tenant-prefixed keys, attachment downloads, SHA-256 checksum per uploaded version | Type validation, malware scanning, signed URLs, object lock | Partial |
| Audit | Module history tables; account and access events written to `security_audit_events` | Central append-only, hash-chained audit service | Partial |
| Abuse protection | In-process throttles on login, reset, password change | Redis-backed limits, global rate limiting | Partial |
| Detection and response | Structured JSON logs with request IDs; `security_events` register | Alerting, incident runbook adopted by operator | Planned |

---

## Open risks

From the Known gaps in [SECURITY.md](../../SECURITY.md):

1. Password-reset links are never delivered: `POST /api/v1/auth/password-reset/confirm` redeems a link, but the request endpoint stores only the token hash and no email adapter exists, so the flow cannot be completed end to end. Invitation acceptance is not implemented: invitations can be listed, created and revoked, but no endpoint redeems the token.
2. Task review and approval status can be set by any tenant member; there is no self-approval check, so maker-checker is not enforced.
3. Free-text `*_reference` actor fields (security events, release acceptance, AI review) are client-supplied.
4. Tokens in browser storage are readable by script in the page.

Further risks found in this review:

5. Throttle counters are per process (`backend/app/core/rate_limit.py`); the `backend/Dockerfile` command does not pass `--proxy-headers`, so behind a proxy every client may share one address key.
6. `GET /api/v1/security/audit-events` and `GET /api/v1/security/events` require only tenant membership, not an admin role.
7. `previous_event_hash` / `event_hash` on `security_audit_events` are accepted from the request body, not computed; the trail is not tamper-evident.
8. No Content-Security-Policy header is set, which raises the impact of the browser-storage gap.
9. Tenant security policies saved through `PUT /api/v1/settings/security` (password complexity, expiry, idle timeout, concurrent-session limit, IP allow-list) are recorded but not enforced; `GET /api/v1/settings/security/effective` reports each of those flags as `False`, and `mfa_available` / `sso_available` as `False`.
10. Any authenticated user can create a tenant (`POST /api/v1/tenants`) and becomes its owner.

The PR-056 report (`docs/audits/pr056-security-auth-hardening.md`, re-run 2026-10-03T11:31Z, status **BLOCKED**, 0 critical, 1 high, 0 medium, 7 low, 55 info) found one HIGH `PRIVILEGED_ROUTE` finding, seven LOW `PASSWORD` findings asking for manual review of password-related files without a hash marker (`core/config.py`, `core/exceptions.py`, `core/logging.py`, `models/password_reset.py`, `models/__init__.py`, `api/v1/access.py`, `api/v1/settings.py`), 53 INFO `AUTHORIZATION` findings flagging privileged role guards for confirmation, and 2 INFO `TENANT_IDENTITY` exemptions (`auth.py`, `tenants.py`). That report is a static source scan, not a penetration test.

The HIGH finding is on `backend/app/api/v1/notifications.py`: "Mutating API module has no obvious authorization guard marker." That router was rewritten on 2026-10-03. Its mutating routes (`POST /notifications/read-all`, `/read`, `/{notification_id}/read`, `/{notification_id}/unread`) only mark the caller's own notifications, and every query starts from `own_notifications(context)`, which scopes rows to `context.tenant.id` and `context.user.id`, so an admin guard would be wrong there. The audit's rule matches text markers (`guard_markers` in `scripts/audit/security_auth_audit.py`) and cannot see owner scoping. Resolving it (an audited owner-scoped exemption, or another control) is a security decision awaiting the team's review. It is open: not fixed, and not a confirmed vulnerability. Until it is resolved the PR-060 gate reads BLOCKED.

---

## Related

- [SECURITY.md](../../SECURITY.md) - team-maintained policy summary
- [Authentication](authentication.md), [Authorization](authorization.md), [Session management](session-management.md)
- [Encryption](encryption.md), [File security](file-security.md), [Audit logging](audit-logging.md), [Incident response](incident-response.md)
- [Multi-tenancy architecture](../architecture/multi-tenancy.md)
- [PR-002 Authentication](../../specs/PR-002-authentication/README.md), [PR-003 Tenancy](../../specs/PR-003-tenancy/README.md), [PR-004 Users and access](../../specs/PR-004-users-access/README.md)
- [PR-047 Enterprise RBAC](../../specs/PR-047-enterprise-rbac/README.md), [PR-048 Audit and security](../../specs/PR-048-audit-security/README.md), [PR-056 Security and auth hardening](../../specs/PR-056-security-auth-hardening/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
