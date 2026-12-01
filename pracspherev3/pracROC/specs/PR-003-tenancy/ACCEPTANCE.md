# PR-003-tenancy — ACCEPTANCE.md

## 1. Purpose

This document defines the acceptance criteria for **PR-003 — Tenancy** of **PracROC**.

PR-003 establishes tenant creation, tenant membership, active-tenant resolution, tenant-aware request handling, tenant isolation, frontend tenant context, tenant-aware API requests, migrations, and isolation testing.

PR-003 may be marked complete only after all mandatory criteria in this document have been implemented and verified.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

PR-003 may be marked complete only after all mandatory acceptance criteria below pass.

Acceptance is a human sign-off. The boxes below stay unticked until a reviewer has observed each criterion; the static review of 2026-10-03 recorded in [CHECKLIST.md](CHECKLIST.md) is not acceptance.

---

## 3. Foundation Dependencies

PR-003 must extend:

```text
PR-001 — Foundation
PR-002 — Authentication
```

- [ ] PR-001 is accepted (application bootstrap, error body, request ID, migrations framework).
- [ ] PR-002 is accepted (`users` table, Bearer access token, `get_current_user`).
- [ ] Tenancy introduces no parallel authentication, error or routing mechanism.

---

## 4. Data Model

- [ ] `tenants` exists with `id`, `name`, `slug`, `is_active`, `created_at`, `updated_at`.
- [ ] `tenants.slug` is unique; inserting a second tenant with the same slug is rejected by the database.
- [ ] `tenant_memberships` exists with `id`, `tenant_id`, `user_id`, `role`, `is_active`, `created_at`, `updated_at`.
- [ ] A second membership for the same (`tenant_id`, `user_id`) is rejected by `uq_tenant_memberships_tenant_user`.
- [ ] Deleting a tenant removes its memberships; deleting a user removes that user's memberships.
- [ ] Model metadata and the migration describe the same objects (no difference reported for these two tables by an Alembic autogenerate comparison).

---

## 5. Tenant Creation

- [ ] An authenticated user can create a tenant with `POST /api/v1/tenants` and receives `201` with `id`, `name`, `slug`, `is_active`.
- [ ] The creator has an active membership with role `owner` in the new tenant.
- [ ] Tenant and owner membership are created atomically: a failure leaves neither row.
- [ ] A duplicate slug returns `409` with `detail` "Tenant slug already exists" and `error.code` `conflict`.
- [ ] A slug with characters outside `a-z`, `0-9`, `-`, or a name shorter than 2 characters, returns `422` with `error.code` `validation_error`.
- [ ] The authorization policy for creating tenants is documented and enforced.
- [ ] Tenant creation is recorded in the audit trail with actor and request ID.

---

## 6. Tenant Directory

- [ ] `GET /api/v1/tenants` returns only tenants where the caller has an active membership and the tenant is active, ordered by name, with the caller's role and entity / client counts.
- [ ] `GET /api/v1/tenants?include_inactive=true` additionally returns deactivated tenants of the caller (flagged `is_active: false`) and never a tenant where the caller's membership is inactive.
- [ ] `GET /api/v1/tenants` returns an empty list for a user with no membership.
- [ ] `GET /api/v1/tenants/{tenant_id}` returns the tenant to a member and `403` to a non-member.
- [ ] `GET /api/v1/tenants/{tenant_id}` returns `404` for an unknown id.
- [ ] `GET /api/v1/tenants/{tenant_id}/members` returns the memberships to a member and `403` to a non-member.
- [ ] All five routes return `401` without a valid Bearer token.

---

## 7. Active Tenant Resolution

- [ ] A tenant-scoped request without `X-Tenant-ID` returns `400` "X-Tenant-ID header is required".
- [ ] A header that is not a UUID returns `400` "Invalid tenant ID".
- [ ] An unknown or inactive tenant returns `404` "Tenant not found".
- [ ] A caller without an active membership returns `403` "Tenant access denied".
- [ ] A caller whose membership was deactivated loses access on the next request.
- [ ] `GET /api/v1/tenant-context` returns the resolved tenant (`id`, `name`, `slug`) and the caller's `role`.
- [ ] `TenantContext` exposes `tenant`, `membership_role`, `user` and `membership` to handlers.
- [ ] The superuser bypass behaves as specified in [SECURITY.md](SECURITY.md) and each use is recorded.

---

## 8. Tenant Isolation

- [ ] With two tenants A and B and a user who belongs only to A, every tenant-scoped route called with `X-Tenant-ID: B` returns `403`.
- [ ] A record id that belongs to B, requested with `X-Tenant-ID: A`, returns `404` on a representative route of each downstream module tested.
- [ ] Every registered router module other than `health.py`, `auth.py` and `tenants.py` resolves `get_tenant_context`.
- [ ] No route accepts a tenant id from the request body or query string as the scope of a query.
- [ ] The PR-056 security audit reports no High tenant-isolation finding.

---

## 9. Frontend

- [ ] After login the tenant list is loaded and one organisation is active.
- [ ] Every API request made while an organisation is active carries `X-Tenant-ID`.
- [ ] The active organisation survives a page reload.
- [ ] Switching organisation in the sidebar changes the header on subsequent requests and no row of the previous organisation remains visible on the current screen.
- [ ] `#organisations` shows the Select Organisation screen (cards, search, role, status, Open Organisation, Create Organisation); opening a card activates it and lands on the dashboard; a deactivated organisation cannot be opened.
- [ ] Creating an organisation from the screen adds it to the list; a duplicate short name shows the conflict message.
- [ ] A user with no organisation sees an empty state offering Create Organisation.
- [ ] Signing out clears the stored organisation; a different user signing in on the same browser does not inherit it.
- [ ] A stored organisation that the user can no longer access is replaced without manual action.
- [ ] The screen matches `specs/mockscreens/01-global-shell/1.9 select-organisation.png` and follows root `DESIGN.md`.

---

## 10. Migration

- [ ] `alembic upgrade head` applies `0003_multitenancy` on a database at `0002_authentication`.
- [ ] `alembic downgrade` from `0003_multitenancy` to `0002_authentication` removes both tables.
- [ ] `alembic heads` shows a single head.

---

## 11. Tests

- [ ] Unit tests cover every branch of `get_tenant_context`.
- [ ] API tests cover the five routes, including denial and validation paths.
- [ ] A two-tenant isolation test exists and passes.
- [ ] Frontend tests cover header injection, bootstrap selection and organisation switch.
- [ ] The backend suite and the frontend type-check, build and tests complete without failure.

---

## 12. Required Verification Commands

Run by the reviewer; not executed in the static review.

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m pytest tests/test_tenancy_unit.py tests/test_shell_tenants_directory.py -q
cd backend && python -m pytest tests/test_security_hardening.py tests/test_audit_rules.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

---

## 13. Evidence to Capture

- Output of each command in section 12, with date and commit hash.
- HTTP transcripts (request and response, including `X-Request-ID`) for: create tenant, duplicate slug, missing header, invalid header, unknown tenant, non-member, deactivated member.
- Two-tenant isolation transcript showing `403` for the foreign tenant.
- Screenshots of the sidebar switcher, the Select Organisation screen and the no-organisation state.
- Browser network capture showing `X-Tenant-ID` before and after a switch.
- The audit record written for a tenant creation.

---

## 14. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Engineering lead | | | |
| Security reviewer | | | |
| QA | | | |
| Product owner | | | |

