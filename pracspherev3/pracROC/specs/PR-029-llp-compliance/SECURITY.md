# PR-029-llp-compliance — SECURITY.md

## 1. Purpose

This document records how **PR-029 — LLP Compliance** authenticates callers, isolates tenants, authorises actions
and records changes as built, and what the target state requires. It stays consistent with root
[SECURITY.md](../../SECURITY.md). Static review of 2026-10-03.

---

## 2. Authentication

- Every route depends on `get_tenant_context`, which depends on `get_current_user`
  (`backend/app/api/deps.py`). A missing or malformed `Authorization: Bearer` header, an invalid or expired
  token, or an inactive user yields 401 before any handler runs.
- The frontend attaches the access token through the axios request interceptor in `frontend/src/api/client.ts`
  and retries once after a refresh on 401. Tokens live in browser storage (a known gap listed in root `SECURITY.md`).
- No route in this module is public, and none accepts an API key or a signed URL.

---

## 3. Tenant isolation

| Query | Scoping as built |
|---|---|
| Workspace list / summary | `LlpComplianceWorkspace.tenant_id == context.tenant.id` |
| Workspace by id | `id` and `tenant_id` (`get_workspace_or_404`) |
| Entity check on create | `Entity.id` and `Entity.tenant_id` |
| Financial-year check on create | `EntityFinancialYear.id`, `tenant_id` and `entity_id` |
| Financial-year labels in summary | `EntityFinancialYear.tenant_id` plus `id IN (...)` |
| Checklist list / summary | `tenant_id` and `workspace_id` |
| Checklist item by id | `id`, `workspace_id` and `tenant_id` |
| History list | `tenant_id` and `workspace_id` |
| Inserts | `tenant_id=context.tenant.id` is set by the server; the request body cannot supply it |

Cross-tenant reference validation: `entity_id` and `financial_year_id` are verified against the tenant on
creation and cannot be changed afterwards. `related_reference_type` / `related_reference_id` on checklist and
history rows are free text and are not validated against anything.

A superuser bypasses membership in `get_tenant_context`: in a tenant where they hold no membership,
`membership_role` becomes `superuser` and they pass `require_admin`; in a tenant where they are a member, their
membership role applies.

Gaps: isolation is enforced only in Python; there is no row-level security and no composite foreign key tying a
child row's `tenant_id` to its workspace. `backend/tests/test_meetings_registers_llp.py` asserts that every statement of
the summary route is tenant-scoped and that the history row written by `update_llp_compliance` carries the
caller's `tenant_id`; no other route has an isolation test.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List / read workspaces, summary, checklist, history | Tenant membership (any role) or superuser | Permission code such as `llp_compliance.read` (proposal) |
| Create workspace | `membership_role` in `{owner, admin, superuser}` | `llp_compliance.manage` (proposal) |
| Update workspace statuses, due dates, notes | same | `llp_compliance.manage`; status moves to `UNDER_REVIEW` by maker, approval by a different user with `llp_compliance.review`; `FILED` only with an SRN by `llp_compliance.file` (proposals) |
| Add / update checklist item | same | `llp_compliance.manage` |
| Add manual history event | same | `llp_compliance.manage`; system events only from the service layer |
| Delete anything | Not possible (no route) | Soft archive by `owner` with reason, audited |

The router does not use `require_permission` (`backend/app/core/permissions.py`) or `require_permission_code`
(`backend/app/core/rbac.py`), and `backend/scripts/seed_permissions.py` seeds no LLP code. The permission codes
above are proposals, not existing identifiers.

The PR-056 security audit report (`docs/audits/pr056-security-auth-hardening.md`) lists this module under
"Privileged membership-role bypass/guard present; confirm this is intentional" (INFO). The guard is the local
`require_admin`.

---

## 5. Sensitive data and PII

- The three tables hold no personal data directly: identifiers, status strings, dates and free-text notes.
- `notes` fields (workspace, checklist item, history) can receive anything a user types, including partner names,
  PAN or DIN. Treat them as potentially personal and keep them inside the tenant boundary; do not log them.
- Due dates and filing statuses are compliance-sensitive business data: an incorrect `FILED` status can hide a
  real default. Changes should be attributable (see section 6).
- Error bodies never include exception text (`backend/app/core/exceptions.py`), and validation errors drop the
  submitted value.

---

## 6. Audit requirements

As built, the module writes its own `llp_compliance_history` rows for creation and for `workspace_status`,
`form8_status` and `form11_status` changes, without an actor and without `event_at`. There is no central audit
record (`backend/app/audit/*` are placeholders) and the router does not write `security_audit_events`.

Target:

| Requirement | Status |
|---|---|
| Every mutation records the acting user id from `TenantContext.user` and the request id | Planned |
| Changes to readiness, partner / contribution / agreement status, due dates, notes and checklist items are recorded | Planned |
| History rows are append-only and system-generated; manual notes are a separate event type that cannot overwrite system events | Partial (no update / delete route; manual events allowed for admins) |
| Attempted cross-tenant access (404 on a foreign workspace) is counted as a security event | Planned |
| Audit records survive entity / financial-year deletion | Planned (cascade delete today) |

---

## 7. Input validation

- Pydantic enforces types, required fields and maximum lengths (statuses 40, `code` 100, `title` 240, `category` 80,
  `related_reference_type` 80, `related_reference_id` 120, `event_type` 80). `code` and `title` need at least two
  characters.
- Path and query ids must parse as UUIDs (422 otherwise).
- Status strings are upper-cased but not checked against a vocabulary. Target: enumerations shared with the
  frontend. `Planned`.
- Explicit `null` is accepted for optional fields on `PATCH`, including those mapped to `NOT NULL` columns; the
  database error is unhandled. Target: schema-level rejection. `Planned`.
- No date rule exists (for example, a due date earlier than the financial-year start). `Planned`.
- Free-text fields are stored as given; the frontend renders them through React, which escapes HTML by default.

---

## 8. Module-specific rules

| Platform rule | Position |
|---|---|
| Maker-checker for critical workflows | Not implemented. One admin can move a form from `NOT_STARTED` to `FILED` in a single `PATCH`. Target: review and approval by a second user before `FILED`, enforced server-side. |
| Filing evidence immutability | Not applicable yet: no acknowledgement, challan or signed form is stored here. When workspaces link to PR-022 records, those records must remain immutable and the link must not be reassignable. |
| AI human review | Not applicable: no AI-derived data enters this module. |
| DSC secrets | Not applicable: no DSC data is handled here; designated-partner DSC usage belongs to PR-023. |
| Portal user separation | Not applicable: the module has no client-portal route. |
| Versioned rules and forms | Not implemented: due dates are typed in and carry no rule reference. A target design records the rule code and version that produced each due date so that a later rule change does not silently alter history. |

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap / target |
|---|---|---|
| Cross-tenant read of a workspace by guessing its id | `tenant_id` predicate on every query; foreign ids return 404 | No database-level enforcement; no alerting |
| Member without admin role changes a filing status | `require_admin` on all mutations | Role is coarse; no permission codes |
| Admin misstates compliance (marks `FILED` without filing) | None | Maker-checker, SRN requirement, actor-attributed audit |
| Forged history (admin posts a misleading event) | Event is stored as submitted; no deletion possible | Separate system and manual event types; actor and request id recorded |
| Compliance history loss | No delete route | Cascade from entity / financial-year deletion; change to `RESTRICT` or soft delete |
| Resource exhaustion through unbounded lists | None | Pagination and limits (PR-057 finding) |
| Token theft from browser storage | Short-lived access token with refresh | Platform-level gap recorded in root `SECURITY.md` |
| Stale route serving after deploy | Operational: restart all uvicorn workers (`scripts/P029.ps1` prints this reminder) | — |

---

## 10. Security gaps

1. No permission codes; authorization is the local role check `require_admin`.
2. No maker-checker on filing status; `FILED` can be set unilaterally and without an SRN.
3. No actor attribution on any row or history event.
4. Partial change recording: readiness, partner / contribution / agreement status, due dates, notes and checklist
   changes are not audited.
5. Manual history events are indistinguishable from system events.
6. Cascade deletes remove compliance history with the entity or financial year.
7. No status vocabulary; `null` reaches `NOT NULL` columns through `PATCH`.
8. Tenant isolation is tested for one route only.
9. No permission-aware frontend: the LLP Annual Filing page shows "Open FY Workspace" and the checklist
   "Done" / "Reopen" buttons to every member; a non-admin is stopped only by the backend 403.

Related: [API.md](API.md), [BACKEND.md](BACKEND.md), [DATABASE.md](DATABASE.md),
[docs/security/authorization.md](../../docs/security/authorization.md),
[docs/security/audit-logging.md](../../docs/security/audit-logging.md),
[docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md).
