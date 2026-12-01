# PR-016-workflow-tasks — SECURITY.md

## 1. Purpose

This document states the security rules for the Workflow & Tasks module and records, rule by rule, what the code enforces today. The module is the platform's maker-checker mechanism, so the difference between "a decision can be recorded" and "a decision is controlled" is the central point of this document.

It is consistent with root [SECURITY.md](../../SECURITY.md), which lists under "Known gaps": task review / approval status can be set by any tenant member; there is no reviewer / approver role or self-approval check yet. Static review of the working tree on 2026-10-03; no security test was executed.

---

## 2. Authentication

- Every route in `backend/app/api/v1/work.py` depends on `get_tenant_context`, which depends on `get_current_user` (`backend/app/api/deps.py`). A request without a valid `Authorization: Bearer` access token is rejected with `401` (`Authentication required`, `Invalid access token` or `Invalid user`).
- The module issues no tokens and stores no credentials.
- There is no unauthenticated route in this module.

---

## 3. Tenant Isolation

### 3.1 As built

- `get_tenant_context` (`backend/app/core/tenancy.py`) reads `X-Tenant-ID`, loads an active tenant and verifies the caller's active membership server-side. Missing or malformed header → `400`; unknown or inactive tenant → `404`; non-member → `403`. A superuser bypasses the membership check.
- All eleven `select` statements in the router filter on the caller's tenant (`tenant_id == context.tenant.id`; `require_tenant_member` filters `TenantMembership.tenant_id`).
- Every insert sets `tenant_id=context.tenant.id`; no schema accepts a tenant ID from the client.
- A task or run of another tenant returns `404`, the same response as a missing record.
- Per-task reviews and approvals are reached only through `get_task_or_404`, so a caller cannot list or add decisions on another tenant's task. The tenant-wide lists `GET /task-reviews` and `GET /task-approvals` filter on the caller's tenant; a `task_id` of another tenant returns an empty list.

### 3.2 Cross-tenant reference validation

| Link written by the client | Checked against the tenant? |
|---|---|
| `workflow_runs.workflow_definition_id` | Yes — `create_workflow_run` |
| `workflow_runs.entity_id`, `financial_year_id`, `compliance_item_id` | No |
| `work_tasks.workflow_run_id` | No |
| `work_tasks.entity_id`, `financial_year_id`, `compliance_item_id`, `document_request_id` | No |
| `work_tasks.assigned_to_user_id` (create and `PATCH`) | Yes — `require_tenant_member` requires an active membership in the caller's tenant, otherwise `400 Invalid assignee`. On `PATCH` it runs only when the assignee changes |

Consequence: a member of tenant A who knows or guesses an entity, financial-year, compliance-item, document-request or run UUID belonging to tenant B can store it on a task or run of tenant A. The API does not return the foreign record's content (read models expose IDs only), so this is a referential-integrity and confused-linkage weakness rather than a direct data disclosure. It becomes a disclosure risk as soon as any screen or endpoint resolves those IDs to names without re-checking the tenant. It must be closed before the screens join to entity or user names.

---

## 4. Authorization Matrix

"Member" is any authenticated user with an active membership in the tenant. "Admin" is `membership_role` in `{owner, admin, superuser}` (`require_admin` in `work.py`). Target permission codes are proposals; none exists in the permission catalog (`backend/scripts/seed_permissions.py` seeds only `access.*` and `teams.*` codes).

| Action | As built | Target |
|---|---|---|
| List / read definitions, runs, tasks, reviews, approvals (including the tenant-wide `/task-reviews` and `/task-approvals`) | Member | Member with a read permission; "My Work" limited to the caller's own tasks unless the caller holds a team-view permission |
| Create workflow definition | Admin | Permission `workflows.manage` (Planned) |
| Create workflow run | Admin | Permission `workflows.run` (Planned) |
| Create task | Member | Permission `tasks.manage` (Planned) |
| Update task (assignee, dates, SLA, priority, status) | Member — any task in the tenant | Assignee, creator or holder of `tasks.manage`; status only through allowed transitions |
| Set `review_status` / `approval_status` by `PATCH` | Member | Not possible; removed from `TaskUpdate` |
| Record a review | Member — including the task's creator or assignee | Permission `tasks.review` (Planned); caller must not be the creator or assignee |
| Record an approval | Member — including the task's creator or assignee | Permission `tasks.approve` (Planned); caller must not be the creator, the assignee or (where a review is required) acting before the review is approved |
| Delete anything | No route | No hard delete; cancel through a transition |

The router does not use `require_permission` (PR-004) or `require_permission_code` (PR-047).

---

## 5. Maker-Checker Rules

Platform rule 10 requires critical workflows to support maker-checker approval.

### 5.1 As built

- A review and an approval can each be recorded as a separate row against a task.
- The row is always attributed to the authenticated caller. `reviewer_user_id` and `approver_user_id` in the request body are ignored (`create_task_review`, `create_task_approval`); two tests in `backend/tests/test_security_hardening.py` assert this.
- The task's creator is likewise taken from the session (`create_task`).
- The decision and its mirror on the task are committed in one transaction.

### 5.2 Not enforced

1. **No separation of duties.** The user who created the task, or the user it is assigned to, can post the review and the approval for it.
2. **No checker role.** Any tenant member can review and approve, whatever their role.
3. **Status can be forged without a decision row.** `PATCH /tasks/{task_id}` accepts `review_status` and `approval_status`, so a member can mark a task `APPROVED` with no `task_approvals` row and no record of who did it.
4. **A task can be created already approved.** `POST /tasks` accepts `review_status` and `approval_status` in the body.
5. **No ordering.** An approval can be recorded with no review, or after a rejected review.
6. **Decision values are free text.** Any string up to 40 characters is a valid decision.
7. **Decision time can still be client-supplied.** The server sets `reviewed_at` / `approved_at` only when the body omits them and the status is in `DECISION_STATUSES`; a value in the body is stored as sent. The review and approval read models now expose the server-side `created_at`, which a reader can compare with the stated decision time.
8. **No protection against repeated or conflicting decisions.** Several users can each post an approval; the task shows whichever was written last.

Until items 1 to 4 are closed, an `APPROVED` status on a task is not evidence that an independent checker approved the work, and no other module should treat it as a gate for filing.

### 5.3 Target (not yet implemented)

Implement in `backend/app/workflows/approvals.py`, called from the review and approval routes: verify the checker permission; reject with `403` when the caller is the task's creator or assignee; reject with `409` when the task is not awaiting the decision; restrict decision values to the agreed vocabulary; always set the decision timestamp on the server and ignore any client value; write a task history row and an audit event in the same transaction.

---

## 6. Sensitive Data and PII

- The module stores work metadata: titles, notes, comments, dates and user IDs. It stores no passwords, tokens, identity numbers, DSC material or filing documents.
- `title`, `notes` and `comments` are free text and may contain client names, director names or filing details typed by users. Treat them as confidential tenant data: do not log them and do not include them in error messages.
- User identity is stored as foreign keys to `users.id`. If a user is deleted, `ON DELETE SET NULL` clears the creator, assignee, reviewer or approver reference and the attribution of a past decision is lost (see [DATABASE.md](DATABASE.md)). Target: users are deactivated, not deleted, so attribution survives.

---

## 7. Audit Requirements

| Event | As built | Target |
|---|---|---|
| Review recorded | Row in `task_reviews` with the acting user | Plus audit event |
| Approval recorded | Row in `task_approvals` with the acting user | Plus audit event |
| Task created | `created_by_user_id` on the row | Plus history row |
| Task status, assignee, due date, priority changed | Row overwritten; no actor, no previous value | History row with actor, old and new value |
| Review / approval status changed by `PATCH` | Row overwritten; no trace | Not possible |
| Definition or run created | No actor stored | Actor column and audit event |

There is no central audit service in the repository (`backend/app/audit/*` are placeholders), so the module cannot yet emit audit events. See [docs/security/audit-logging.md](../../docs/security/audit-logging.md).

---

## 8. Input Validation

- Pydantic enforces types, UUID format, string lengths and `sla_hours >= 1` / `default_sla_hours >= 1`.
- Validation errors return `422` with the rejected input removed from the body (`backend/app/core/exceptions.py`).
- All database access uses SQLAlchemy expressions with bound parameters; the router builds no SQL text.
- Not validated: status vocabulary, existence and tenant of linked IDs, date consistency (`completed_at` before `started_at`, `due_date` in the past), and explicit `null` for required columns on `PATCH`.
- `notes`, `comments` and `description` are unbounded `Text` with no maximum length in the schema.

---

## 9. Threats and Mitigations

| Threat | Mitigation as built | Residual gap |
|---|---|---|
| Reading another tenant's tasks | Tenant filter on every query; membership check | None identified in the router |
| Self-approval of own work | None | Section 5.2 items 1 and 2 |
| Forging an approval without a record | None | Section 5.2 items 3 and 4 |
| Impersonating a reviewer or approver | Actor taken from the session | Closed for creator, reviewer and approver |
| Linking a task to another tenant's record | Definition link only | Section 3.2 |
| Assigning work to a user outside the tenant | `require_tenant_member` on create and on assignee change | No database-level guarantee; a membership deactivated later leaves the assignment in place |
| Tampering with a past decision | No update or delete route for reviews and approvals | No database-level protection; cascade delete with the task |
| Back-dating a decision | Server timestamp when the client omits one; `created_at` exposed in the read model | A client-supplied `reviewed_at` / `approved_at` is still stored as sent |
| Resource exhaustion through large lists or large text | None | No pagination, unbounded text fields |
| Leaking internals in errors | Generic `500` body, request ID only | Unvalidated links reach the database and return `500` instead of a clear `400` |

---

## 10. Security Gaps

1. Maker-checker is recorded but not enforced (section 5.2). Listed in root `SECURITY.md`.
2. Linked records other than the run's definition and the task assignee are not verified against the tenant (section 3.2).
3. Task creation and update are open to every tenant member; there is no permission code for this module.
4. No task history and no audit event; `PATCH` changes are untraceable.
5. Decision and completion timestamps are server-set only when the client omits them; a client value overrides the server.
6. No pagination on list routes (`MEDIUM` findings for `work.py` in `docs/audits/pr057-performance-query-hardening.md`).
7. The frontend has no permission-aware UI (`frontend/src/app/permissions.ts` is a placeholder); every signed-in member sees the Approvals queue of the whole tenant, and the API's `/task-reviews` and `/task-approvals` likewise return every decision in the tenant.
8. No API-level tenant-isolation or authorization test exists for this module ([TESTING.md](TESTING.md)).

Related: [docs/security/authorization.md](../../docs/security/authorization.md), [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md).
