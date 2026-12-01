# PR-016-workflow-tasks — API.md

## 1. Purpose

This document is the API contract for the Workflow & Tasks module. It lists every route declared in `backend/app/api/v1/work.py`, in router order, with the request fields, response models and status codes taken from the source, and then lists the routes the target design still needs.

It records a static review of the working tree on 2026-10-03. No request was sent and no test was executed in this review.

---

## 2. Base Path and Headers

| Item | Value |
|---|---|
| Base path | `/api/v1` (`settings.api_prefix`; `work_router` is included in `backend/app/api/router.py`) |
| OpenAPI tag | `work` |
| `Authorization` | `Bearer <access token>` — required on every route (`get_current_user`, reached through `get_tenant_context`) |
| `X-Tenant-ID` | Tenant UUID — required on every route (`backend/app/core/tenancy.py:get_tenant_context`) |
| `Content-Type` | `application/json` on `POST` and `PATCH` |

The frontend sends both headers from the shared axios client `frontend/src/api/client.ts`.

---

## 3. Endpoint Summary

"Member" means any authenticated user with an active membership in the tenant (or a superuser). "Admin" means `membership_role` in `{owner, admin, superuser}`, checked by the local `require_admin`.

| # | Method | Path | Handler | Purpose | Authorization as built | Status |
|---|---|---|---|---|---|---|
| 1 | GET | `/workflows` | `list_workflows` | List workflow definitions | Member | Built |
| 2 | POST | `/workflows` | `create_workflow` | Create a workflow definition | Admin | Built |
| 3 | GET | `/workflow-runs` | `list_workflow_runs` | List workflow runs | Member | Built |
| 4 | POST | `/workflow-runs` | `create_workflow_run` | Start a run for a definition | Admin | Built |
| 5 | GET | `/workflow-runs/{run_id}` | `get_workflow_run` | Read one run | Member | Built |
| 6 | GET | `/tasks` | `list_tasks` | List tasks | Member | Built |
| 7 | POST | `/tasks` | `create_task` | Create a task | Member | Built |
| 8 | GET | `/tasks/{task_id}` | `get_task` | Read one task | Member | Built |
| 9 | PATCH | `/tasks/{task_id}` | `update_task` | Update assignment, dates, SLA, priority and statuses | Member | Built |
| 10 | GET | `/task-reviews` | `list_all_task_reviews` | List review records across the tenant's tasks | Member | Built |
| 11 | GET | `/task-approvals` | `list_all_task_approvals` | List approval records across the tenant's tasks | Member | Built |
| 12 | GET | `/tasks/{task_id}/reviews` | `list_task_reviews` | List review records of a task | Member | Built |
| 13 | POST | `/tasks/{task_id}/reviews` | `create_task_review` | Record a review decision | Member | Built |
| 14 | GET | `/tasks/{task_id}/approvals` | `list_task_approvals` | List approval records of a task | Member | Built |
| 15 | POST | `/tasks/{task_id}/approvals` | `create_task_approval` | Record an approval decision | Member | Built |

There is no `PATCH` or `DELETE` for definitions, runs, reviews or approvals, and no `DELETE` for tasks.

---

## 4. Workflow Definitions

### 4.1 `GET /api/v1/workflows`

| Query parameter | Type | Notes |
|---|---|---|
| `is_active` | boolean, optional | When present, filters on `workflow_definitions.is_active` |

Returns `200` with `list[WorkflowDefinitionRead]`, ordered by `name`. No pagination.

### 4.2 `POST /api/v1/workflows`

Request body `WorkflowDefinitionCreate`:

| Field | Type | Required | Validation / behaviour |
|---|---|---|---|
| `code` | string | yes | 2–80 characters; stored uppercased |
| `name` | string | yes | 2–220 characters |
| `module` | string | yes | max 80 characters; stored uppercased |
| `description` | string or null | no | |
| `default_sla_hours` | integer or null | no | `>= 1` |
| `version` | string | no | default `"1"`, max 20 characters |
| `is_active` | boolean | no | default `true` |

Returns `201` with `WorkflowDefinitionRead` (the fields above plus `id`). `403` with detail `Workflow administration permission required` when the caller is not an admin. Duplicate `code` / `version` pairs are accepted: there is no uniqueness check.

---

## 5. Workflow Runs

### 5.1 `GET /api/v1/workflow-runs`

| Query parameter | Type | Notes |
|---|---|---|
| `status` | string, optional | Exact, case-sensitive match on `workflow_runs.status`. Stored values are uppercase, so `status=running` returns nothing |

Returns `200` with `list[WorkflowRunRead]`, ordered by `created_at` descending. No pagination.

### 5.2 `POST /api/v1/workflow-runs`

Request body `WorkflowRunCreate`:

| Field | Type | Required | Validation / behaviour |
|---|---|---|---|
| `workflow_definition_id` | UUID | yes | Must be a definition of the caller's tenant, otherwise `400 Invalid workflow definition` |
| `entity_id` | UUID or null | no | Stored as supplied; tenant ownership not checked |
| `financial_year_id` | UUID or null | no | Stored as supplied; tenant ownership not checked |
| `compliance_item_id` | UUID or null | no | Stored as supplied; tenant ownership not checked |
| `run_reference` | string or null | no | max 100 characters |
| `status` | string | no | default `RUNNING`, max 40 characters, stored uppercased, any value accepted |
| `started_at` | datetime or null | no | Client-supplied; not set by the server |
| `completed_at` | datetime or null | no | Client-supplied |
| `notes` | string or null | no | |

Returns `201` with `WorkflowRunRead` (the fields above plus `id`). `403` when the caller is not an admin. An inactive definition (`is_active = false`) is accepted. Creating a run creates no tasks.

### 5.3 `GET /api/v1/workflow-runs/{run_id}`

Returns `200` with `WorkflowRunRead`, or `404 Workflow run not found` when the run does not exist in the caller's tenant.

---

## 6. Tasks

### 6.1 `GET /api/v1/tasks`

| Query parameter | Type | Notes |
|---|---|---|
| `status` | string, optional | Exact, case-sensitive match on `work_tasks.status` |
| `assigned_to_user_id` | UUID, optional | |
| `entity_id` | UUID, optional | |
| `priority` | string, optional | Exact, case-sensitive match |

Returns `200` with `list[TaskRead]`, ordered by `due_date` ascending. The list covers every task in the tenant; it is not restricted to the caller. No pagination. There is no filter for `workflow_run_id`, `review_status`, `approval_status`, `module` or a due-date range.

### 6.2 `POST /api/v1/tasks`

Request body `TaskCreate`:

| Field | Type | Required | Validation / behaviour |
|---|---|---|---|
| `title` | string | yes | 2–240 characters |
| `task_type` | string | no | default `TASK`, max 60, stored uppercased |
| `module` | string or null | no | max 80, stored uppercased when present |
| `workflow_run_id` | UUID or null | no | Stored as supplied; not checked against the tenant |
| `entity_id` | UUID or null | no | Stored as supplied; not checked |
| `financial_year_id` | UUID or null | no | Stored as supplied; not checked |
| `compliance_item_id` | UUID or null | no | Stored as supplied; not checked |
| `document_request_id` | UUID or null | no | Stored as supplied; not checked |
| `assigned_to_user_id` | UUID or null | no | When present, must be a user with an active membership in the caller's tenant (`require_tenant_member`), otherwise `400 Invalid assignee` |
| `created_by_user_id` | UUID or null | no | **Ignored.** The handler always stores `context.user.id` |
| `due_date` | date or null | no | |
| `sla_hours` | integer or null | no | `>= 1` |
| `sla_due_at` | datetime or null | no | Client-supplied; not derived from `sla_hours` |
| `priority` | string | no | default `NORMAL`, max 40, stored uppercased |
| `status` | string | no | default `OPEN`, max 40, stored uppercased |
| `review_status` | string | no | default `NOT_REQUIRED`, max 40, stored uppercased |
| `approval_status` | string | no | default `NOT_REQUIRED`, max 40, stored uppercased |
| `completed_at` | datetime or null | no | Client-supplied on create; not derived from `status` |
| `notes` | string or null | no | |

Returns `201` with `TaskRead` (the fields above plus `id`, `created_at`, `updated_at`), or `400 Invalid assignee`. Any tenant member may call it.

### 6.3 `GET /api/v1/tasks/{task_id}`

Returns `200` with `TaskRead`, or `404 Task not found` (`get_task_or_404`).

### 6.4 `PATCH /api/v1/tasks/{task_id}`

Request body `TaskUpdate` — every field optional; only fields present in the body are applied (`model_dump(exclude_unset=True)`):

`assigned_to_user_id` (UUID), `due_date` (date), `sla_hours` (integer `>= 1`), `sla_due_at` (datetime), `priority`, `status`, `review_status`, `approval_status` (strings, max 40, uppercased when non-empty), `completed_at` (datetime), `notes` (string).

Returns `200` with `TaskRead`, `400 Invalid assignee`, or `404 Task not found`. Behaviour to note:

- When `assigned_to_user_id` is supplied and differs from the current assignee, `require_tenant_member` checks that the new assignee has an active membership in the caller's tenant; otherwise `400 Invalid assignee` is raised before any field is changed.
- When `status` is supplied and `completed_at` is not, the server maintains `completed_at`: it is set to the current UTC time when the new status is in `CLOSED_TASK_STATUSES` (`COMPLETED`, `DONE`, `CLOSED`) and was empty, and cleared when the task moves to any other status. A client-supplied `completed_at` in the same body is applied as sent.
- `title`, `task_type`, `module` and the five link columns cannot be changed.
- `review_status` and `approval_status` can be set directly, without a review or approval record. This is the maker-checker gap recorded in root `SECURITY.md`.
- No transition rule is applied: any status string replaces the current one.
- An explicit `null` for `priority`, `status`, `review_status` or `approval_status` is passed to a `NOT NULL` column. The router does not guard against it; a database integrity error would surface as the generic `500` body (inferred from source, not executed).

---

## 7. Reviews and Approvals

`DECISION_STATUSES` in `work.py` is `{APPROVED, REJECTED, CHANGES_REQUESTED, COMPLETED}`. It is used only to decide whether the server timestamps a decision; it does not restrict the values accepted.

### 7.1 `GET /api/v1/task-reviews`

| Query parameter | Type | Notes |
|---|---|---|
| `task_id` | UUID, optional | Limits the list to one task. The task is not looked up, so an unknown or foreign ID returns an empty list, not `404` |
| `status` | string, optional | Uppercased by the handler, then matched exactly on `task_reviews.review_status` |

Returns `200` with `list[TaskReviewRead]` for the whole tenant, newest first (`created_at` descending). No pagination.

### 7.2 `GET /api/v1/task-approvals`

Same query parameters (`task_id`, `status` matched on `task_approvals.approval_status` after uppercasing). Returns `200` with `list[TaskApprovalRead]` for the whole tenant, newest first. No pagination. The list is not limited to decisions the caller may take.

### 7.3 `GET /api/v1/tasks/{task_id}/reviews`

Returns `200` with `list[TaskReviewRead]`, newest first (`created_at` descending), or `404 Task not found`.

### 7.4 `POST /api/v1/tasks/{task_id}/reviews`

Request body `TaskReviewCreate`:

| Field | Type | Required | Validation / behaviour |
|---|---|---|---|
| `review_status` | string | no | default `PENDING`, max 40, stored uppercased, any value accepted |
| `reviewed_at` | datetime or null | no | Used as sent when supplied. When omitted, the server sets the current UTC time if the uppercased status is in `DECISION_STATUSES`, otherwise leaves it null. A client can therefore still back-date a decision |
| `comments` | string or null | no | |
| `reviewer_user_id` | UUID or null | no | **Ignored.** The handler always stores `context.user.id` |

Returns `201` with `TaskReviewRead` (`id`, `task_id`, `reviewer_user_id`, `review_status`, `reviewed_at`, `comments`, `created_at`). Side effect in the same commit: `work_tasks.review_status` is set to the same uppercased value. `404 Task not found` when the task is not in the caller's tenant.

### 7.5 `GET /api/v1/tasks/{task_id}/approvals`

Returns `200` with `list[TaskApprovalRead]`, newest first, or `404 Task not found`.

### 7.6 `POST /api/v1/tasks/{task_id}/approvals`

Request body `TaskApprovalCreate`: `approval_status` (default `PENDING`, max 40, uppercased), `approved_at` (datetime or null; used as sent when supplied, otherwise set by the server when the status is in `DECISION_STATUSES`), `comments` (string or null), `approver_user_id` (**ignored**; the handler stores `context.user.id`).

Returns `201` with `TaskApprovalRead` (`id`, `task_id`, `approver_user_id`, `approval_status`, `approved_at`, `comments`, `created_at`). Side effect in the same commit: `work_tasks.approval_status` is set to the same value. No check is made that the caller differs from the task's creator or assignee, that a review exists, or that the caller holds a checker role.

---

## 8. Response Models

All read models are declared in `backend/app/schemas/work.py` with `from_attributes=True`. Each inherits its create model and adds `id`:

| Read model | Fields added to the create model |
|---|---|
| `WorkflowDefinitionRead`, `WorkflowRunRead` | `id` only — no `created_at` / `updated_at` |
| `TaskRead` | `id`, `created_at`, `updated_at` |
| `TaskReviewRead`, `TaskApprovalRead` | `id`, `task_id`, `created_at` — no `updated_at` |

No read model exposes `tenant_id`.

---

## 9. Status Codes and Error Body

| Code | Raised by | Detail text |
|---|---|---|
| 200 / 201 | Handlers | — |
| 400 | `get_tenant_context` | `X-Tenant-ID header is required`, `Invalid tenant ID` |
| 400 | `create_workflow_run` | `Invalid workflow definition` |
| 400 | `require_tenant_member` (from `create_task`, `update_task`) | `Invalid assignee` |
| 401 | `get_current_user` | `Authentication required`, `Invalid access token`, `Invalid user` |
| 403 | `get_tenant_context` | `Tenant access denied` |
| 403 | `require_admin` | `Workflow administration permission required` |
| 404 | `get_tenant_context` | `Tenant not found` |
| 404 | `get_workflow_run`, `get_task_or_404` | `Workflow run not found`, `Task not found` |
| 422 | Request validation | List of `{type, loc, msg}` items |
| 500 | Unhandled exception | `Internal server error` |

No route raises `409`. A linked ID that does not exist (for example an unknown `entity_id` on `POST /tasks`) is not validated by the router; the foreign key would reject it at commit and the generic handler would return `500` (inferred from source, not executed).

Every error keeps FastAPI's `detail` and adds an `error` object (`backend/app/core/exceptions.py`):

```json
{
  "detail": "Task not found",
  "error": {
    "code": "not_found",
    "message": "Task not found",
    "request_id": "<X-Request-ID of the request>"
  }
}
```

---

## 10. Example

Request:

```http
POST /api/v1/tasks HTTP/1.1
Authorization: Bearer <access-token>
X-Tenant-ID: 6f1c2f0e-3a51-4c7e-9a43-0d2b8f5e7a10
Content-Type: application/json

{
  "title": "Prepare AOC-4",
  "task_type": "preparation",
  "module": "annual_filing",
  "entity_id": "0b9d6c1a-52d3-4f0b-8a37-6f1f2f3c4d5e",
  "assigned_to_user_id": "c2a7e9b4-1d6f-4e2a-b8c3-9a0b1c2d3e4f",
  "due_date": "2026-10-20",
  "sla_hours": 48,
  "priority": "high",
  "review_status": "pending",
  "approval_status": "pending"
}
```

Response `201` (shape from `TaskRead`; identifiers are illustrative):

```json
{
  "workflow_run_id": null,
  "entity_id": "0b9d6c1a-52d3-4f0b-8a37-6f1f2f3c4d5e",
  "financial_year_id": null,
  "compliance_item_id": null,
  "document_request_id": null,
  "title": "Prepare AOC-4",
  "task_type": "PREPARATION",
  "module": "ANNUAL_FILING",
  "assigned_to_user_id": "c2a7e9b4-1d6f-4e2a-b8c3-9a0b1c2d3e4f",
  "created_by_user_id": "<id of the authenticated user>",
  "due_date": "2026-10-20",
  "sla_hours": 48,
  "sla_due_at": null,
  "priority": "HIGH",
  "status": "OPEN",
  "review_status": "PENDING",
  "approval_status": "PENDING",
  "completed_at": null,
  "notes": null,
  "id": "9d4e1f6a-7b8c-4d2e-a1f0-3c5b7d9e2f41",
  "created_at": "<server timestamp>",
  "updated_at": "<server timestamp>"
}
```

Recording an approval:

```http
POST /api/v1/tasks/9d4e1f6a-7b8c-4d2e-a1f0-3c5b7d9e2f41/approvals HTTP/1.1
Authorization: Bearer <access-token>
X-Tenant-ID: 6f1c2f0e-3a51-4c7e-9a43-0d2b8f5e7a10
Content-Type: application/json

{ "approval_status": "approved", "comments": "Figures agree with the signed financial statements." }
```

The response carries `approval_status: "APPROVED"`, `approver_user_id` of the caller and a server-set `approved_at` (because `APPROVED` is in `DECISION_STATUSES` and no `approved_at` was sent), and the task's `approval_status` becomes `APPROVED`.

---

## 11. Planned Endpoints (not implemented)

Names below are proposals. None exists in the router.

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/workflows/{workflow_id}` | Read one definition with its steps | Planned |
| PATCH | `/workflows/{workflow_id}` | Edit or deactivate a definition; a structural change creates a new version | Planned |
| PATCH | `/workflow-runs/{run_id}` | Controlled run transitions (complete, cancel) | Planned |
| GET | `/workflow-runs/{run_id}/tasks` | Tasks of one run | Planned |
| POST | `/tasks/{task_id}/transitions` | Start, block, submit for review, complete, cancel — validated against the transition table, `409` when not allowed | Planned |
| POST | `/tasks/{task_id}/reassign` | Change assignee and write a history row (the membership check already exists in `PATCH`) | Planned |
| GET | `/tasks/{task_id}/history` | Status, assignment and decision history | Planned |
| GET | `/tasks?assigned_to=me` | The caller's own queue | Planned |
| GET | `/approvals/pending` | The caller's own review / approval queue, excluding tasks the caller prepared (the existing `/task-reviews` and `/task-approvals` return every decision in the tenant) | Planned |

Planned changes to existing routes: pagination on all seven list routes (see [docs/api/pagination.md](../../docs/api/pagination.md)); removal of `review_status` and `approval_status` from `TaskCreate` and `TaskUpdate`; `reviewed_at`, `approved_at` and `completed_at` always set by the server (today a client value is accepted); `created_at` / `updated_at` in the definition and run read models; tenant validation of every linked ID with a `400` response (only the definition and the assignee are checked today); maker-checker checks on the review and approval routes with a `403` response.
