# PR-048-audit-security — CHECKLIST.md

## 1. Purpose

Implementation checklist for the audit and security batch. Items are ticked only where the
source file was opened and the content confirmed during the 2026-10-03 static review.
Runtime items (migrations, tests, builds, smoke, sign-off) stay open.

---

## 2. Database and migration

- [x] `backend/migrations/versions/0048_audit_security.py` exists; `revision="0048_audit_security"`, `down_revision="0047_enterprise_rbac"`
- [x] Creates `security_audit_events`, `security_events`, `access_reviews`, `security_history`
- [x] `tenant_id` NOT NULL, FK `tenants.id` ON DELETE CASCADE, indexed on all four tables
- [x] `entity_id` FK `entities.id` ON DELETE SET NULL, indexed (audit events, security events)
- [x] Indexes on `event_category`, `event_type`, `severity`, `status` (events), `status` (reviews)
- [x] `downgrade()` drops the four tables in reverse order
- [x] `0049_observability` declares `down_revision="0048_audit_security"` (linear chain intact)
- [ ] Models declare the same indexes as the migration (drift: category / type / severity / status only in migration)
- [ ] Append-only enforcement (trigger or grants) for `security_audit_events`, `security_history` — Planned
- [ ] Check constraints or lookups for severity / status / category — Planned
- [ ] `alembic upgrade head` executed and `alembic heads` shows a single head — runtime, open
- [ ] `alembic downgrade -1` round trip verified on a scratch database — runtime, open

## 3. Models and schemas

- [x] `backend/app/models/security_audit_event.py` — `SecurityAuditEvent`, 24 business columns + mixin
- [x] `backend/app/models/security_event.py` — `SecurityEvent`, defaults `INFO` / `OPEN`
- [x] `backend/app/models/access_review.py` — `AccessReview`, defaults `USER_ACCESS` / `DRAFT`, counts 0
- [x] `backend/app/models/security_history.py` — `SecurityHistory`
- [x] All four exported from `backend/app/models/__init__.py`
- [x] `backend/app/schemas/security.py` — Create / Read schemas for all four, `SecurityEventUpdate`; lengths match columns; `summary` and `review_name` `min_length=2`; counts `ge=0`
- [ ] Enum validation for severity / status / category in schemas — Planned

## 4. Router and registration

- [x] `backend/app/api/v1/security.py` declares 10 routes in the order listed in `API.md`
- [x] Registered in `backend/app/api/router.py` via `include_router(security_router, prefix=settings.api_prefix)`
- [x] `require_security_admin` guards every `POST` / `PATCH` (role set `owner`, `admin`, `superuser`)
- [x] Every select filters `tenant_id == context.tenant.id`; `tenant_id` on insert comes from the context
- [x] `entity_id` validated inside the tenant on audit-event and security-event create (400 `Invalid entity`)
- [x] Upper-casing of category / type / severity / status / module / outcome / review type / history statuses
- [x] History side effects: `SECURITY_EVENT_CREATED`, `SECURITY_EVENT_STATUS_CHANGED` (only on status change), `ACCESS_REVIEW_CREATED`
- [x] `GET /security/history` limited to 500 rows; no `DELETE` routes exist
- [ ] Server-side `event_hash` / `previous_event_hash` computation and verification — Planned
- [ ] Status transition rules and automatic `resolved_at` — Planned
- [ ] History rows carry `actor_reference` and `event_at` — Planned
- [ ] `PATCH /security/access-reviews/{id}` and detail routes — Planned
- [ ] `limit` / `offset` on list routes — Planned
- [ ] Permission-code guard via PR-047 `require_permission_code` — Planned

## 5. Automatic audit capture

- [x] `backend/app/api/v1/auth.py:_record_account_event` writes `ACCOUNT` events (`PROFILE_UPDATED`, `PASSWORD_CHANGE_FAILED`, `PASSWORD_CHANGED`, `SESSION_REVOKED`, `PASSWORD_RESET_COMPLETED`) per active tenant with IP and user agent
- [x] `backend/app/api/v1/access.py:_audit` writes `ACCESS` events for member, invitation and team mutations
- [x] `backend/app/api/v1/directors_kmp.py` writes `DATA_CHANGE` / `DIRECTOR_KMP_APPOINTMENT_UPDATED` with before / after when the snapshot changed
- [x] `backend/app/api/v1/settings.py` writes `SETTINGS` / `TENANT_SETTINGS_UPDATED` and exposes `GET /settings/changes`
- [x] `backend/app/audit/{events,middleware,service}.py` confirmed as one-line placeholders (no central service)
- [ ] Shared `record_audit_event` service adopted by all routers — Planned
- [ ] `request_reference` (`X-Request-ID`), `session_reference`, IP and UA on every automatic event — Planned
- [ ] Consistent `actor_reference` format across writers — Planned
- [ ] Login success / failure audited — Planned
- [ ] Filings, documents, DSC, billing, registers and other modules audited — Planned

## 6. Frontend

- [x] `frontend/src/api/security.ts` — `listSecurityAuditEvents`, `listSecurityEvents`, `getSecurityEvent`, `listAccessReviews` over `apiClient`
- [x] `frontend/src/pages/security/SecurityDashboardPage.tsx` wired: five `Statistic` cards, searchable security-event table, row click → `#security/events/<id>`
- [x] `frontend/src/pages/security/SecurityEventDetailsPage.tsx` wired: `getSecurityEvent`, descriptions, resolution notes
- [x] `frontend/src/pages/security/LoginHistoryPage.tsx` is a `PendingScreen` placeholder
- [x] `frontend/src/App.tsx`: `staticRoutes['#security']`, `staticRoutes['#security/login-history']`, pattern `^#security\/events\/<ID>$`
- [x] `frontend/src/app/navigation.ts`: Settings → "Audit & Security" (`#security`); Users & Access → "Login History" (`#security/login-history`)
- [ ] Loading / empty / error states with `QueryState`; 404 handling on details — Planned
- [ ] Create / triage actions for owners and admins — Planned
- [ ] Audit-event and access-review lists with filters — Planned
- [ ] `LoginHistoryPage` wired to `listLoginHistory` (`frontend/src/api/access.ts`) — Planned
- [ ] Rebuild on `Page` / `StatCard` / `SectionCard` / `StatusTag` / `FilterBar` per `DESIGN.md` — Planned
- [ ] TanStack Query via `useTenantQuery` — Planned

## 7. Security and PII

- [x] Reads require tenant membership; writes require owner / admin / superuser
- [x] `auth.py` writer excludes passwords, hashes and tokens from events and logs (per docstring and code)
- [ ] Actor taken from context, body `actor_reference` ignored on `POST /security/*` — Planned (root `SECURITY.md` known gap)
- [ ] PII classification / redaction in `before_json` / `after_json` — Planned
- [ ] Retention policy and legal hold — Planned
- [ ] Superuser cross-tenant access audited — Planned

## 8. Tests

- [x] `backend/tests/test_security_models.py` — 4 model tenant tests present
- [x] `backend/tests/test_security_tenant_isolation.py` — 2 static source assertions present
- [x] Writer tests present in `test_access_teams.py`, `test_directors_tenant_lists.py`, `test_settings_tenant_settings.py`, `test_shell_auth_account.py`; session history in `test_access_login_history.py`
- [ ] API tests for all 10 routes (200 / 201 / 400 / 403 / 404 / 422) — Planned
- [ ] Behavioural two-tenant isolation test — Planned
- [ ] Frontend unit tests and Playwright spec — Planned
- [ ] `cd backend && python -m pytest -q` executed — runtime, open
- [ ] `cd frontend && npx tsc --noEmit` and `npm run build` executed — runtime, open

## 9. Documentation

- [x] `README.md`, `SPEC.md`, `REQUIREMENTS.md`, `ACCEPTANCE.md`, `API.md`, `DATABASE.md`, `FRONTEND.md`, `BACKEND.md`, `SECURITY.md`, `TESTING.md`, `MIGRATION.md`, `CHECKLIST.md` complete in this folder
- [x] Consistent with root `SECURITY.md` (client-supplied `*_reference` actor fields listed as a known gap there)
- [x] `docs/security/audit-logging.md`, `docs/security/session-management.md`, `docs/database/audit.md` exist with full content (no longer title-only; owned by the docs writers, content not re-reviewed in this batch)
- [ ] `CHANGELOG.md` entry for PR-048 (none found on 2026-10-03; team-maintained)

## 10. Acceptance

- [ ] Manual smoke script in `TESTING.md` §6 executed with evidence captured
- [ ] `ACCEPTANCE.md` criteria reviewed; exclusions agreed
- [ ] Sign-off table completed

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
