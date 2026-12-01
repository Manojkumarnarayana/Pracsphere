# PR-003-tenancy — SECURITY.md

## 1. Purpose

This document states the security rules of **PR-003 — Multi-Tenancy**, how the code enforces tenant isolation today, and where it falls short. Tenant isolation is the platform's primary confidentiality control: a leak across tenants exposes one firm's client and statutory data to another. Findings are from a static review on 2026-10-03; no request was sent and no test was run. Stay consistent with root [SECURITY.md](../../SECURITY.md), section "Authorization and tenant isolation".

Core rules of this batch (all retained):

- Never accept tenant context without membership verification.
- All tenant-owned data must be filtered by `tenant_id`.
- Cross-tenant access must return `403` or `404`.
- Tenant isolation must be covered by tests.

---

## 2. Authentication

Every tenancy route requires a Bearer access token. `get_current_user` (`backend/app/api/deps.py`) rejects a missing or malformed header, an undecodable token and an unknown or inactive user with `401`. `get_tenant_context` depends on `get_current_user`, so tenant resolution never runs for an unauthenticated caller.

The access token carries no tenant claim. The tenant is chosen per request by header and verified against the database each time, so a membership change takes effect on the next request without waiting for token expiry.

---

## 3. Tenant Isolation

### 3.1 Resolution

`get_tenant_context` (`backend/app/core/tenancy.py`) is the single gate for tenant-scoped routes:

```text
X-Tenant-ID ──► UUID parse ──► tenant exists and is_active ──► caller has an active membership
                 400              404                            403 (unless superuser)
```

The client's header is treated as a request, not as proof. `get_membership` filters on `tenant_id`, `user_id` and `is_active`.

### 3.2 Query scoping

Isolation of data is by convention: each handler of a later module adds `<Model>.tenant_id == context.tenant.id` to its queries. Nothing in the ORM layer or in PostgreSQL adds the filter automatically.

Controls that check the convention at source level:

- `scripts/audit/audit_rules.py` — `TENANT_CONTEXT_EXEMPTIONS` allows only `health.py` (`NO_TENANT_DATA`), `auth.py` and `tenants.py` (`USER_SCOPED`) to skip `get_tenant_context`; `tenant_context_violations()` verifies the replacement control route by route.
- `backend/tests/test_audit_rules.py` — asserts that exemption set, and that every other route module references `get_tenant_context`.
- `backend/tests/test_*_tenant_isolation.py` (five files, PR-047 to PR-051 modules) — assert that named `tenant_id == context.tenant.id` filter strings are present in the router source.

These are text and syntax-tree checks. They show that a filter is written, not that a cross-tenant request is refused.

### 3.3 Directory routes

`backend/app/api/v1/tenants.py` runs before a tenant is selected. `list_tenants` is scoped to the caller's own memberships. `get_tenant_for_user` and `list_members` take `tenant_id` from the path and call `get_membership` for the caller before returning data.

### 3.4 Cross-tenant references

A request body of a later module may carry ids of other records (client, entity, document). Validating that such an id belongs to the active tenant is the responsibility of each handler; this batch provides no shared helper for it (Planned).

---

## 4. Authorization Matrix

| Action | Required as built | Target |
|---|---|---|
| List own tenants | Authenticated user | Same |
| Create tenant | Authenticated user | Explicit policy: platform permission, approval or quota; audited |
| Read tenant by id | Active member or superuser | Same; refuse inactive tenants; identical response for "unknown" and "not a member" |
| List members by tenant id | Active member (any role) or superuser | Same roles as `GET /api/v1/access/members`, which requires `owner` / `admin` / `superuser` |
| Resolve tenant context | Active member of an active tenant, or superuser | Same; superuser only through an explicit, logged support-access flow |
| Rename tenant | No route in this module; `PUT /api/v1/settings/organisation` (settings module) allows `owner` / `admin` / `superuser` and is audited | `owner`; audited |
| Deactivate tenant | No route | `owner` or platform administrator; audited |
| Reactivate tenant | No route | Platform administrator; audited |

Roles known to the code: `owner`, `admin`, `member` (stored in `tenant_memberships.role`), and the synthetic `superuser`. Fine-grained permissions are PR-004 and PR-047.

---

## 5. Sensitive Data and PII

- `tenants`: organisation name and slug. Low sensitivity, but the list of a user's tenants reveals client relationships of a practice. `GET /api/v1/tenants` also returns entity and client counts, computed only for tenants in which the caller holds an active membership.
- `tenant_memberships`: who belongs to which organisation and in what role. `GET /tenants/{tenant_id}/members` exposes `user_id`, `role`, `is_active` to every member; it returns no names or e-mail addresses.
- Browser: the active tenant and the tenant list (`id`, `name`, `slug`, `is_active`) are stored in `localStorage` under `pracroc-tenant` and are not removed at sign-out.
- API responses are sent with `Cache-Control: no-store` by the security-headers middleware in `backend/app/main.py`.

---

## 6. Audit Requirements

| Event | Required | As built |
|---|---|---|
| Tenant created (actor, tenant id, slug, request id) | Yes | Not recorded |
| Owner membership created | Yes | Not recorded |
| Tenant deactivated / reactivated | Yes | Operation does not exist |
| Superuser acting in a tenant without membership | Yes | Not recorded |
| Denied tenant access (`403`) | Should be available for security monitoring | Only the access log line with status code |

There is no central audit service (`backend/app/audit/*` are placeholders). PR-048 defines security event tables; this module does not write to them. The settings module does: a tenant rename through `PUT /api/v1/settings/organisation` records a `SecurityAuditEvent` of type `TENANT_SETTINGS_UPDATED`.

---

## 7. Input Validation

- `X-Tenant-ID` must parse as a UUID; anything else is `400` before any query runs.
- `tenant_id` path parameters are typed `UUID`; other values are `422`.
- `TenantCreate`: `name` 2–200 characters, `slug` 2–120 characters matching `^[a-z0-9-]+$`.
- Validation error bodies omit the rejected input (`validation_exception_handler`).
- All queries use SQLAlchemy bound parameters; no SQL is built from strings in this module.
- Not validated: a name consisting only of whitespace; reserved slugs; the slug pattern in `backend/scripts/create_tenant.py`.

---

## 8. Module-Specific Rules

1. A tenant id from the client is never a scope by itself; scope is always `context.tenant.id` after verification.
2. A tenant id must not be accepted from a request body or query string as the scope of a tenant-owned query.
3. Actor fields of tenant-owned records are taken from `context.user`, never from the request body (root `SECURITY.md`).
4. Permission evaluation uses only the caller's own membership in the active tenant (`context.membership`); a user's role in tenant A gives nothing in tenant B. `backend/tests/test_rbac_tenant_isolation.py` and `test_permission_check_uses_only_the_callers_role` guard this in later modules.
5. Deactivating a membership or a tenant must cut access immediately. Built for the header path; not built for `GET /tenants/{tenant_id}` (inactive tenant still readable by members).
6. Tenants are deactivated, not deleted, so statutory history and filing evidence keep their parent.
7. CORS must list `X-Tenant-ID` explicitly and never use a wildcard origin. `backend/app/main.py` lists the header in `allow_headers`; `backend/app/core/config.py` refuses a `*` origin outside local environments.

---

## 9. Threats and Mitigations

| Threat | Mitigation as built | Residual risk |
|---|---|---|
| Caller sends another tenant's id in `X-Tenant-ID` | Membership lookup → `403` | None identified at this layer |
| Handler omits the `tenant_id` filter | Source-level audit rules and marker tests | No runtime or database guard; a new query can leak until an audit run catches it |
| Record id of another tenant passed in a path or body | Each handler must filter by `tenant_id` | Not centrally enforced or tested |
| Removed member keeps using a valid token | Membership checked per request | None for tenant-scoped routes |
| Tenant id enumeration | UUID v4 ids | `404` vs `403` on `GET /tenants/{tenant_id}` confirms existence |
| Compromised superuser account | — | Full read/write in every tenant, unlogged |
| Mass tenant creation by one account | — | No limit, no rate limit on `POST /tenants` |
| Slug squatting (registering another firm's name) | Uniqueness only | No ownership verification or reserved list |
| Previous user's organisation reused after sign-out on a shared browser | Server refuses a non-member with `403` | Organisation name of the previous user remains visible in the sidebar and in `localStorage` |
| Stale rows displayed after switching organisation | Query cache cleared on switch | Pages that keep rows in component state keep showing the previous organisation's data until navigation |
| Orphaned tenant (no active owner) | — | Not prevented |

---

## 10. Security Gaps

1. No HTTP-level test proves cross-tenant denial; existing isolation tests inspect source text, and `backend/tests/test_shell_tenants_directory.py` covers only the directory listing by calling the handler directly.
2. Superuser bypass is global and unaudited; the rule "only through explicit administrative flows" is unmet.
3. Tenant creation is open to every authenticated user and unaudited (PR-054 report: `create_tenant` has "no obvious authorization marker").
4. `GET /tenants/{tenant_id}` ignores `is_active` and discloses tenant existence through `404` / `403`.
5. `GET /tenants/{tenant_id}/members` is available to any member, while the equivalent PR-004 listing is restricted to administrators.
6. Isolation relies on per-handler discipline; there is no tenant-scoped repository base and no PostgreSQL row-level security.
7. Frontend tenant state is not cleared at sign-out and is not reconciled with the server list.
8. No rate limit or quota on tenant creation.
9. Duplicate-slug handling is expected to return `500` instead of `409` (see [BACKEND.md](BACKEND.md) section 6.1); the generic body leaks nothing, but the defect hides a normal client error.

---

## 11. Related Audit Evidence

Read the report headers before quoting; reports are regenerated.

| Report | Entry for this module |
|---|---|
| `docs/audits/pr052-enterprise-audit.md` | INFO `TENANT_ISOLATION` — exemption applied to `tenants.py`, replacement control verified; MEDIUM `AUTHORIZATION` for `tenants.py` |
| `docs/audits/pr054-api-contract-validation.md` | MEDIUM `RESPONSE_MODEL` (`tenant_context`), INFO `TENANT_ISOLATION` (exemption), MEDIUM `AUTHORIZATION` (`create_tenant`) |
| `docs/audits/pr056-security-auth-hardening.md` | INFO `TENANT_IDENTITY` — exemption applied to `tenants.py` |
| `docs/audits/pr057-performance-query-hardening.md` | MEDIUM `UNBOUNDED_QUERY` and `PAGINATION` for `tenants.py` |

An audit result is evidence of source-level review, not proof of isolation at runtime.

