# Workflow engine

This document describes how PracROC models work: tasks, reviews, approvals, workflow definitions and workflow runs (batch PR-016), the maker-checker rule the platform requires, and the target workflow engine that is not yet built. It is for backend and frontend engineers who create or consume tasks from other modules (compliance items, document requests, filings) and for reviewers assessing the maker-checker gap recorded in the root `SECURITY.md`.

## Position in the platform flow

```text
Compliance item / Document request / Filing workspace
        │  (optional links: compliance_item_id, document_request_id,
        │   entity_id, financial_year_id)
        ▼
 workflow_definitions ──► workflow_runs ──► work_tasks ──┬─► task_reviews
 (tenant-owned, versioned                                └─► task_approvals
  by a free-text `version`)
```

The master plan places "MAKER-CHECKER REVIEW" between "VALIDATION" and "MCA FILING". In the code today that step is represented only by status fields and decision rows on a task; nothing blocks a filing on a missing approval.

## Current implementation

### Files

| Piece | Path |
| --- | --- |
| Router (`tags=["work"]`, registered under `/api/v1` in `backend/app/api/router.py`) | `backend/app/api/v1/work.py` |
| Models | `backend/app/models/workflow_definition.py`, `workflow_run.py`, `work_task.py`, `task_review.py`, `task_approval.py` |
| Schemas | `backend/app/schemas/work.py` |
| Migration | `backend/migrations/versions/0016_workflow_tasks.py` (`revision = "0016_workflow_tasks"`, `down_revision = "0015_compliance_calendar_reminders"`) |
| Tests | `backend/tests/test_work_models.py`, `backend/tests/test_compliance_work_api.py` |
| Frontend | `frontend/src/api/work.ts` (`listWorkflows`, `listWorkflowRuns`, `listTasks`); pages `frontend/src/pages/work/MyWorkPage.tsx`, `ApprovalsPage.tsx`, `WorkflowRunsPage.tsx` at `#work/my-work`, `#work/approvals`, `#work/workflow-runs` (none renders `PendingScreen`) |
| Engine package | `backend/app/workflows/{engine,definitions,transitions,approvals}.py` — placeholders (one comment line each, no code) |
| Legacy scaffold models | `backend/app/models/task.py`, `backend/app/models/workflow.py` — 2-line placeholders; the real tables are the five above |

### Tables (migration `0016_workflow_tasks`)

| Table | Key columns | Defaults |
| --- | --- | --- |
| `workflow_definitions` | `tenant_id` (FK `tenants.id` CASCADE), `code`, `name`, `module`, `description`, `default_sla_hours`, `version`, `is_active` | `version="1"`, `is_active=true` |
| `workflow_runs` | `tenant_id`, `workflow_definition_id` (FK RESTRICT), `entity_id`, `financial_year_id` (FK `entity_financial_years.id`), `compliance_item_id`, `run_reference`, `status`, `started_at`, `completed_at`, `notes` | `status="RUNNING"` |
| `work_tasks` | `tenant_id`, `workflow_run_id`, `entity_id`, `financial_year_id`, `compliance_item_id`, `document_request_id`, `title`, `task_type`, `module`, `assigned_to_user_id`, `created_by_user_id`, `due_date`, `sla_hours`, `sla_due_at`, `priority`, `status`, `review_status`, `approval_status`, `completed_at`, `notes` | `task_type="TASK"`, `priority="NORMAL"`, `status="OPEN"`, `review_status="NOT_REQUIRED"`, `approval_status="NOT_REQUIRED"` |
| `task_reviews` | `tenant_id`, `task_id` (FK `work_tasks.id` CASCADE), `reviewer_user_id`, `review_status`, `reviewed_at`, `comments` | `review_status="PENDING"` |
| `task_approvals` | `tenant_id`, `task_id` (FK CASCADE), `approver_user_id`, `approval_status`, `approved_at`, `comments` | `approval_status="PENDING"` |

Every table has `tenant_id` indexed (`ix_<table>_tenant_id`). All link FKs to entities, financial years, compliance items, document requests and users are `ondelete="SET NULL"`. There is no unique constraint on `(tenant_id, code)` for definitions and no `*_history` table for tasks: a task's status history is not recorded, only its current values.

### Status values

Statuses are free-text `String(40)` columns; the router upper-cases values it writes and does not validate them against a list. The only sets the code recognises are:

```python
# backend/app/api/v1/work.py
DECISION_STATUSES = {"APPROVED", "REJECTED", "CHANGES_REQUESTED", "COMPLETED"}
CLOSED_TASK_STATUSES = {"COMPLETED", "DONE", "CLOSED"}
```

Defaults give the implied vocabularies: task `OPEN` → (`COMPLETED` | `DONE` | `CLOSED`); review/approval `NOT_REQUIRED` | `PENDING` → one of `DECISION_STATUSES`; run `RUNNING`. The frontend renders whatever value is stored through `StatusTag`.

### Endpoints (router order)

| Method | Path | Behaviour as built | Write guard |
| --- | --- | --- | --- |
| GET | `/api/v1/workflows` | List tenant definitions, filter `is_active`, order by `name` | membership |
| POST | `/api/v1/workflows` | Create definition; `code` and `module` upper-cased | `require_admin` |
| GET | `/api/v1/workflow-runs` | List runs, filter `status`, newest first | membership |
| POST | `/api/v1/workflow-runs` | Create run; definition must belong to the tenant (else 400 "Invalid workflow definition") | `require_admin` |
| GET | `/api/v1/workflow-runs/{run_id}` | Fetch one run (404 if not in tenant) | membership |
| GET | `/api/v1/tasks` | List tasks, filters `status`, `assigned_to_user_id`, `entity_id`, `priority`, order by `due_date` | membership |
| POST | `/api/v1/tasks` | Create task; `created_by_user_id` always taken from the session; assignee must be an active member (`require_tenant_member`, else 400 "Invalid assignee") | membership |
| GET | `/api/v1/tasks/{task_id}` | Fetch one task | membership |
| PATCH | `/api/v1/tasks/{task_id}` | Partial update; re-validates a changed assignee; sets `completed_at` server-side when status enters `CLOSED_TASK_STATUSES` and clears it on reopen | membership |
| GET | `/api/v1/task-reviews` | Tenant-wide review decisions, filters `task_id`, `status` | membership |
| GET | `/api/v1/task-approvals` | Tenant-wide approval decisions, filters `task_id`, `status` | membership |
| GET | `/api/v1/tasks/{task_id}/reviews` | Reviews of one task, newest first | membership |
| POST | `/api/v1/tasks/{task_id}/reviews` | Append a review row; `reviewer_user_id` from the session; `reviewed_at` stamped by the server for decision statuses; copies the status onto `work_tasks.review_status` | membership |
| GET | `/api/v1/tasks/{task_id}/approvals` | Approvals of one task | membership |
| POST | `/api/v1/tasks/{task_id}/approvals` | Append an approval row; `approver_user_id` from the session; `approved_at` stamped for decision statuses; copies the status onto `work_tasks.approval_status` | membership |

`require_admin` in this router allows `membership_role` in `{owner, admin, superuser}`. It is applied only to workflow definitions and runs. Neither `core/permissions.py:require_permission` nor `core/rbac.py:require_permission_code` is used by this router.

### What the code enforces today

- Tenant isolation: every query filters by `context.tenant.id`; `get_task_or_404` hides other tenants' tasks as 404. Assignees must hold an active `tenant_memberships` row in the same tenant. Other referenced IDs are not checked against the tenant: `POST /tasks` stores `workflow_run_id`, `entity_id`, `financial_year_id`, `compliance_item_id` and `document_request_id` as supplied, and `POST /workflow-runs` validates only `workflow_definition_id`.
- The `status` and `priority` filters on `GET /tasks` and `GET /workflow-runs` are compared as supplied (not upper-cased), while writes upper-case the stored value; the `/task-reviews` and `/task-approvals` filters are upper-cased.
- Actor identity: `created_by_user_id`, `reviewer_user_id` and `approver_user_id` are set from `TenantContext.user`; the matching request-body fields in `TaskCreate`, `TaskReviewCreate`, `TaskApprovalCreate` are accepted by the schema but ignored.
- Server timestamps: `completed_at`, `reviewed_at`, `approved_at` are set by the server when a closing status is written (a client-supplied timestamp is still accepted if present). `completed_at` is stamped only by `PATCH /tasks/{id}`; `POST /tasks` stores whatever `completed_at` the body carries, even for a task created as `COMPLETED`.
- Reviews and approvals are append-only rows; a later decision adds a row rather than editing the previous one.

Tests in `backend/tests/test_compliance_work_api.py` cover the non-member assignee rejection, `completed_at` on close/reopen, server-stamped approval decisions and tenant scoping of the tenant-wide review/approval lists. They were not executed in this review.

## Maker-checker rule and the known gap

Platform rule 10 requires critical workflows to support maker-checker approval. The root `SECURITY.md` records the current gap verbatim under "Known gaps":

> Task review/approval status can be set by any tenant member; there is no reviewer/approver role or self-approval check yet.

Concretely, as built:

1. Any active member can `POST /tasks/{id}/approvals` with `approval_status="APPROVED"`, including the user who created or is assigned the task.
2. `PATCH /tasks/{id}` accepts `review_status` and `approval_status` directly, so the decision tables can be bypassed.
3. No downstream module checks `work_tasks.approval_status` before acting. Filing, form-instance and compliance-item status changes are independent CRUD updates.
4. Workflow definitions carry no step list, so there is no notion of "the next required step" and no transition table to validate against.

## Target design (not built)

The master plan reserves `backend/app/workflows/engine.py`, `definitions.py`, `transitions.py` and `approvals.py`. All four are placeholders. The intended shape, consistent with the data already in place:

```text
                 ┌──────────────── definitions.py ────────────────┐
                 │ load step graph for workflow_definitions.code  │
                 │ + version (steps, required roles, SLA, gates)  │
                 └──────────────┬─────────────────────────────────┘
                                ▼
 module event ──► engine.py: start_run(definition, context links)
                  ├─ creates workflow_runs row + first work_tasks
                  ├─ transitions.py: allowed (from_status → to_status)
                  │     per task_type; rejects anything else with 409
                  └─ approvals.py: maker-checker gate
                        · reviewer/approver must hold a permission
                          (codes to be added through PR-047 RBAC)
                        · actor ≠ maker (created_by / assignee)
                        · decision rows remain the only write path;
                          PATCH no longer accepts review/approval status
```

| Target item | Status | Notes |
| --- | --- | --- |
| Step definitions per workflow (JSON or table) with ordered steps, role per step, SLA | Planned | `workflow_definitions` has no step storage; proposal: a `workflow_steps` table or a `steps_json` column via a new migration |
| Transition table with allowed status moves and 409 on invalid moves | Planned | Today any string is accepted |
| Self-approval block and reviewer/approver permission | Planned | Gap recorded in root `SECURITY.md`; permission codes do not exist yet (`backend/scripts/seed_permissions.py` and the `permissions` / `rbac_permissions` tables would need entries) |
| Task history table (`work_task_history`) recording status, assignee and SLA changes | Planned | No history rows exist for tasks |
| SLA evaluation (`sla_due_at` breach → escalation) | Planned | Needs a scheduler; see `event-driven-design.md` — no workers exist |
| Downstream gates: filing cannot move to filed while the linked task's `approval_status` is not `APPROVED` | Planned | Cross-module check to live in the engine, not in the filing router |
| Automatic task creation from compliance items, document requests and filing workspaces | Planned | Links exist as nullable FKs; nothing creates tasks automatically |
| Permission-based authorisation replacing the local `require_admin` | Planned | Use `core/rbac.py:require_permission_code` once codes are seeded |

Any new column or table above must arrive through an Alembic migration (platform rule 7) and every decision must stay an appended row (platform rule 4).

## Related

- Spec: [`../../specs/PR-016-workflow-tasks/README.md`](../../specs/PR-016-workflow-tasks/README.md)
- Upstream data the tasks link to: [`../../specs/PR-014-compliance-engine/README.md`](../../specs/PR-014-compliance-engine/README.md), [`../../specs/PR-013-documents/README.md`](../../specs/PR-013-documents/README.md)
- RBAC and permission codes: [`../../specs/PR-047-enterprise-rbac/README.md`](../../specs/PR-047-enterprise-rbac/README.md), [`../security/authorization.md`](../security/authorization.md)
- Root policy: [`../../SECURITY.md`](../../SECURITY.md)
- Sibling docs: [`event-driven-design.md`](event-driven-design.md), [`compliance-engine.md`](compliance-engine.md), [`backend-architecture.md`](backend-architecture.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
