# PR-048-audit-security — REQUIREMENTS.md

## 1. Purpose

Testable requirements for the audit and security module, each with its status against the
working tree on 2026-10-03. Module code `AUD`. Status values: `Built`, `Partial`, `Planned`.

---

## 2. Scope

Covers `security_audit_events`, `security_events`, `access_reviews`, `security_history`, the
`/api/v1/security/*` router, automatic audit writes from other routers, the security pages and
their tests. Session history storage (`auth_sessions`) is referenced where the master plan's
"IP logging / session history" planks depend on it.

---

## 3. Database — `REQ-AUD-DB`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUD-DB-001 | Table `security_audit_events` must exist with the columns listed in `DATABASE.md` §3.1 | Built | `backend/migrations/versions/0048_audit_security.py`, `backend/app/models/security_audit_event.py` |
| REQ-AUD-DB-002 | Table `security_events` must exist with `severity` default `INFO` and `status` default `OPEN` | Built | migration `server_default`, model `default` |
| REQ-AUD-DB-003 | Table `access_reviews` must exist with `review_type` default `USER_ACCESS`, `status` default `DRAFT`, counts default 0 | Built | same |
| REQ-AUD-DB-004 | Table `security_history` must exist | Built | same |
| REQ-AUD-DB-005 | Every table must carry a NOT NULL `tenant_id` FK to `tenants.id` with `ondelete="CASCADE"` and an index | Built | `ix_<table>_tenant_id` in migration |
| REQ-AUD-DB-006 | `entity_id` on audit and security events must FK to `entities.id` with `ondelete="SET NULL"` and an index | Built | migration |
| REQ-AUD-DB-007 | Indexes must exist on `event_category`, `event_type` (audit events) and `severity`, `status` (security events), `status` (access reviews) | Built (migration only) | migration creates them; models do not declare them |
| REQ-AUD-DB-008 | Model and migration index declarations must agree | Partial | models declare `index=True` only on `tenant_id`, `entity_id` |
| REQ-AUD-DB-009 | `security_audit_events` and `security_history` must be append-only at database level (trigger or revoked `UPDATE`/`DELETE`) | Planned | nothing in migration |
| REQ-AUD-DB-010 | Status, severity and category columns must be constrained to the documented vocabularies (check constraint or lookup) | Planned | free-text `String` columns |
| REQ-AUD-DB-011 | A composite index `(tenant_id, event_at)` must support the default list ordering | Planned | not present |

---

## 4. Backend — `REQ-AUD-BE`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUD-BE-001 | Router `security.py` must be registered under `/api/v1` | Built | `backend/app/api/router.py` line `include_router(security_router, prefix=settings.api_prefix)` |
| REQ-AUD-BE-002 | Creating an audit event must upper-case `event_category`, `event_type`, `module_code`, `outcome` | Built | `create_audit_event` |
| REQ-AUD-BE-003 | Creating a security event must write a `security_history` row `SECURITY_EVENT_CREATED` in the same transaction | Built | `create_security_event` (`db.flush()` then history insert, one `commit`) |
| REQ-AUD-BE-004 | Changing a security event's `status` must write `SECURITY_EVENT_STATUS_CHANGED` with `from_status` / `to_status` | Built | `update_security_event` |
| REQ-AUD-BE-005 | Creating an access review must write `ACCESS_REVIEW_CREATED` | Built | `create_access_review` |
| REQ-AUD-BE-006 | A supplied `entity_id` must belong to the caller's tenant, else 400 `Invalid entity` | Built | `create_audit_event`, `create_security_event` |
| REQ-AUD-BE-007 | History rows written by the router must record `actor_reference` and `event_at` | Planned | router sets neither |
| REQ-AUD-BE-008 | `resolved_at` must be set when a security event enters `RESOLVED` or `DISMISSED` and cleared when reopened | Planned | only client-supplied |
| REQ-AUD-BE-009 | Status transitions must follow `OPEN → INVESTIGATING → RESOLVED / DISMISSED` (reopen allowed) | Planned | any string accepted |
| REQ-AUD-BE-010 | A shared `record_audit_event` service in `backend/app/audit/service.py` must be the single write path for audit events | Planned | file is a one-line comment |
| REQ-AUD-BE-011 | `event_hash` must be computed server-side (SHA-256 over canonical row content + `previous_event_hash`) and `previous_event_hash` must point to the tenant's previous event | Planned | both fields stored as received |
| REQ-AUD-BE-012 | Access reviews must support update (status, counts, findings, completion) | Planned | no `PATCH` route |
| REQ-AUD-BE-013 | List endpoints must accept `limit` (≤500) and `offset` | Planned | only `/security/history` has `.limit(500)` |

---

## 5. Automatic audit capture — `REQ-AUD-AUD`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUD-AUD-001 | Account changes (profile, password change, password reset, session revoke) must write an audit event per active tenant membership | Built | `backend/app/api/v1/auth.py:_record_account_event` |
| REQ-AUD-AUD-002 | Access administration (member update, invitation create/revoke, team CRUD, team membership) must write audit events | Built | `backend/app/api/v1/access.py:_audit` |
| REQ-AUD-AUD-003 | Director / KMP appointment updates must write a `DATA_CHANGE` event with before / after snapshots when something changed | Built | `backend/app/api/v1/directors_kmp.py` |
| REQ-AUD-AUD-004 | Tenant settings saves must write `TENANT_SETTINGS_UPDATED` with before / after and changed field names | Built | `backend/app/api/v1/settings.py` |
| REQ-AUD-AUD-005 | Successful and failed logins must be recorded (audit event or `LOGIN_FAILED` security event) | Planned | login writes only `auth_sessions`; failures only hit the throttle counter |
| REQ-AUD-AUD-006 | Filing submissions, document uploads / versions, DSC usage, billing, register updates and other compliance-relevant mutations must write audit events | Planned | no writer in those routers |
| REQ-AUD-AUD-007 | Every automatically written event must carry `request_reference` (`X-Request-ID`), `ip_address` and `user_agent` | Partial | only `ACCOUNT` events carry IP / UA; none carry the request id |
| REQ-AUD-AUD-008 | `actor_reference` must use one identifier format across writers | Planned | e-mail in `auth.py` / `settings.py`; user id in `access.py` / `directors_kmp.py` |

---

## 6. API — `REQ-AUD-API`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUD-API-001 | `GET /security/audit-events` must filter by `q`, `entity_id`, `event_category`, `event_type`, `module_code` and order by `event_at` desc (nulls last), `created_at` desc | Built | `list_audit_events` |
| REQ-AUD-API-002 | `POST /security/audit-events` must return 201 with `SecurityAuditEventRead` | Built | router |
| REQ-AUD-API-003 | `GET /security/events` must filter by `q`, `entity_id`, `event_type`, `severity`, `status` | Built | `list_security_events` |
| REQ-AUD-API-004 | `GET /security/events/{event_id}` must return 404 `Security event not found` outside the tenant | Built | `get_security_event` |
| REQ-AUD-API-005 | `PATCH /security/events/{event_id}` must apply only fields present in the body (`exclude_unset`) | Built | `update_security_event` |
| REQ-AUD-API-006 | `GET /security/access-reviews` must filter by `status`; `POST` returns 201 | Built | router |
| REQ-AUD-API-007 | `GET /security/history` must return at most 500 newest rows; `POST` returns 201 | Built | router |
| REQ-AUD-API-008 | Errors must use the `detail` + `error{code,message,request_id}` body | Built | `backend/app/core/exceptions.py` |
| REQ-AUD-API-009 | `DELETE` must not exist for audit events or history | Built | no such routes |
| REQ-AUD-API-010 | A `GET /security/audit-events/{id}` detail route and a `GET /security/access-reviews/{id}` route must exist | Planned | not declared |

---

## 7. Frontend — `REQ-AUD-FE`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUD-FE-001 | `#security` must render the dashboard with counts for security events, open events, high / critical, audit events, open access reviews | Built | `SecurityDashboardPage.tsx` |
| REQ-AUD-FE-002 | The dashboard must list security events with search and link each row to `#security/events/<id>` | Built | same |
| REQ-AUD-FE-003 | `#security/events/<id>` must render the event's references, timestamps, severity, status and resolution notes | Built | `SecurityEventDetailsPage.tsx`; `App.tsx` pattern route |
| REQ-AUD-FE-004 | API calls must go through `frontend/src/api/security.ts` over the shared axios client | Built | `listSecurityAuditEvents`, `listSecurityEvents`, `getSecurityEvent`, `listAccessReviews` |
| REQ-AUD-FE-005 | Pages must show loading, empty and error states using `QueryState` | Planned | no error state; details page stays on "Loading" |
| REQ-AUD-FE-006 | Administrators must be able to create a security event and change its status / assignment / disposition from the UI | Planned | no mutation calls in the client |
| REQ-AUD-FE-007 | Audit events and access reviews must be listed, filterable and viewable, not only counted | Planned | counts only |
| REQ-AUD-FE-008 | `#security/login-history` must render session history from `listLoginHistory` | Planned | `LoginHistoryPage` is a `PendingScreen` |
| REQ-AUD-FE-009 | Pages must use `Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar` per `DESIGN.md` | Planned | antd used directly with inline styles |

---

## 8. Security and tenancy — `REQ-AUD-SEC`, `REQ-AUD-TEN`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUD-SEC-001 | Write routes must require `membership_role` in `{owner, admin, superuser}` | Built | `require_security_admin` |
| REQ-AUD-SEC-002 | Read routes must require tenant membership | Built | `get_tenant_context` |
| REQ-AUD-SEC-003 | Authorization must move to a permission code via `require_permission_code` (PR-047) | Planned | local role check |
| REQ-AUD-SEC-004 | `actor_reference` on API-created rows must be taken from the authenticated context, not the body | Planned | body value stored; root `SECURITY.md` known gap |
| REQ-AUD-SEC-005 | Secrets (passwords, hashes, tokens) must never be serialised into `before_json` / `after_json` | Partial | `auth.py` docstring and writers avoid them; no central guard |
| REQ-AUD-SEC-006 | PII in snapshots must be masked or classified per a documented policy | Planned | none |
| REQ-AUD-TEN-001 | Every select on the four tables must filter `tenant_id == context.tenant.id` | Built | `backend/tests/test_security_tenant_isolation.py` asserts the source text |
| REQ-AUD-TEN-002 | `tenant_id` on insert must come from the context, never from the body | Built | schemas have no `tenant_id` field |

---

## 9. Testing and documentation — `REQ-AUD-TEST`, `REQ-AUD-DOC`

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-AUD-TEST-001 | Model-level tenant tests for all four models | Built | `backend/tests/test_security_models.py` |
| REQ-AUD-TEST-002 | Static tenant-filter assertions on the router | Built | `backend/tests/test_security_tenant_isolation.py` |
| REQ-AUD-TEST-003 | API tests for every route (201 / 200 / 400 / 403 / 404) with a fake session | Planned | none |
| REQ-AUD-TEST-004 | Tests that each automatic writer records the expected event | Partial | `test_access_teams.py`, `test_directors_tenant_lists.py`, `test_settings_tenant_settings.py`, `test_shell_auth_account.py` |
| REQ-AUD-TEST-005 | Frontend tests for the dashboard and details pages | Planned | none |
| REQ-AUD-DOC-001 | Spec folder complete to the 12-file standard | Built | this folder |

---

## 10. Traceability summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| DB | 7 | 1 | 3 |
| BE | 6 | 0 | 7 |
| AUD | 4 | 1 | 3 |
| API | 9 | 0 | 1 |
| FE | 4 | 0 | 5 |
| SEC / TEN | 4 | 1 | 3 |
| TEST / DOC | 3 | 1 | 2 |

Nothing was executed in this review; "Built" means the source declares the behaviour.
