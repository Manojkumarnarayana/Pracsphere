# PR-016-workflow-tasks — REQUIREMENTS.md

## 1. Purpose

This document lists the testable requirements for the Workflow & Tasks batch. The master plan gives the batch seven deliverables: tasks, assignments, maker-checker, review, approvals, workflow transitions and SLA tracking. Each requirement below is one "must" statement with an ID, a status and the evidence path.

Status values: `Built` (present in the working tree), `Partial` (present but incomplete against the statement), `Planned` (not present). Statuses come from a static review on 2026-10-03; nothing was executed.

Module code: `WFT`.

---

## 2. Scope

In scope: the five tables created by `0016_workflow_tasks`, the routes in `backend/app/api/v1/work.py`, the workflow service package `backend/app/workflows/`, the screens under `frontend/src/pages/work/`, and the tests and documents of this batch.

Out of scope: reminders and notifications (PR-015, PR-037), compliance rule evaluation (PR-014), filing workspaces (PR-017 to PR-020), automation rules (PR-045), the permission catalog (PR-047) and the central audit log (PR-048).

---

## 3. Database Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-WFT-DB-001 | The schema must provide `workflow_definitions`, `workflow_runs`, `work_tasks`, `task_reviews` and `task_approvals`, created by an Alembic migration | Built | `backend/migrations/versions/0016_workflow_tasks.py` |
| REQ-WFT-DB-002 | Every table must carry a non-null, indexed `tenant_id` with a foreign key to `tenants.id` | Built | Models and migration; indexes `ix_<table>_tenant_id` |
| REQ-WFT-DB-003 | A task must be linkable to a workflow run, entity, financial year, compliance item and document request through foreign keys | Built | `backend/app/models/work_task.py` |
| REQ-WFT-DB-004 | A workflow definition must be unique per `(tenant_id, code, version)` | Planned | No unique constraint in the migration |
| REQ-WFT-DB-005 | Status, priority and decision columns must be restricted to a controlled vocabulary | Planned | All are `String(40)` with defaults only |
| REQ-WFT-DB-006 | Actor columns (`created_by_user_id`, `reviewer_user_id`, `approver_user_id`) and the queue filters must be indexed | Partial | `assigned_to_user_id` is indexed; the three actor columns are not (`docs/audits/pr055-database-integrity.md`) |
| REQ-WFT-DB-007 | Every change to a task's status, assignee, due date, priority or decision status must be recorded in a history table | Planned | No history table |
| REQ-WFT-DB-008 | A workflow definition must hold ordered steps with a maker role and a checker role per step | Planned | Definition is metadata only |

---

## 4. Backend Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-WFT-BE-001 | The system must store and list workflow definitions per tenant with code, name, module, default SLA, version and active flag | Built | `list_workflows`, `create_workflow` |
| REQ-WFT-BE-002 | A workflow run must be rejected unless its definition belongs to the caller's tenant | Built | `create_workflow_run` (HTTP 400) |
| REQ-WFT-BE-003 | The entity, financial year and compliance item of a run must be verified to belong to the caller's tenant | Planned | Stored as supplied |
| REQ-WFT-BE-004 | The system must create tasks with type, module, assignee, due date, SLA hours, priority and optional links | Built | `create_task` |
| REQ-WFT-BE-005 | Every linked ID on a task, and its assignee, must be verified to belong to the caller's tenant | Partial | `require_tenant_member` checks the assignee in `create_task` / `update_task`; the five link IDs are stored without lookup |
| REQ-WFT-BE-006 | A review or approval must be stored as its own row and mirrored on the task in the same transaction | Built | `create_task_review`, `create_task_approval` (one `db.commit()`) |
| REQ-WFT-BE-007 | Task and run status must change only through transitions listed in an allowed-transition table | Planned | `backend/app/workflows/transitions.py` is a placeholder |
| REQ-WFT-BE-008 | `sla_due_at` must be computed from `sla_hours`, falling back to the definition's `default_sla_hours` | Planned | Client-supplied field |
| REQ-WFT-BE-009 | The system must identify tasks whose SLA deadline or due date has passed and expose them as breached / overdue | Planned | No calculation, no worker |
| REQ-WFT-BE-010 | `reviewed_at`, `approved_at`, `completed_at`, `started_at` must be set by the server | Partial | `create_task_review` / `create_task_approval` set the decision time and `update_task` maintains `completed_at` only when the client omits the field; `started_at` and the run's `completed_at` are client-supplied |
| REQ-WFT-BE-011 | Starting a run must create its tasks from the definition's steps, and the run must complete when its tasks are complete | Planned | `backend/app/workflows/engine.py` is a placeholder |
| REQ-WFT-BE-012 | Definitions must be editable only by creating a new version; existing runs keep the version they started with | Planned | No update route |
| REQ-WFT-BE-013 | Business rules must live in a service layer, not in route handlers | Planned | Handlers query and commit directly |

---

## 5. API Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-WFT-API-001 | The API must expose list / create for definitions, list / create / read for runs, list / create / read / update for tasks, and list / create for reviews and approvals under `/api/v1` | Built | 15 routes in `work.py` (including tenant-wide `GET /task-reviews` and `GET /task-approvals`); `backend/app/api/router.py` |
| REQ-WFT-API-002 | The task list must filter by status, assignee, entity and priority | Built | `list_tasks` |
| REQ-WFT-API-003 | Every list route must paginate and cap the page size | Planned | `UNBOUNDED_QUERY` and `PAGINATION` findings for `work.py` in `docs/audits/pr057-performance-query-hardening.md` |
| REQ-WFT-API-004 | Read models must expose `created_at` and `updated_at` | Partial | `backend/app/schemas/work.py`: `TaskRead` has both; `TaskReviewRead` / `TaskApprovalRead` have `created_at` only; definition and run read models have neither |
| REQ-WFT-API-005 | Errors must use the platform error body (`detail` plus `error{code,message,request_id}`) | Built | `backend/app/core/exceptions.py` (platform level) |
| REQ-WFT-API-006 | `PATCH /tasks/{task_id}` must not accept `review_status` or `approval_status` | Planned | Both fields are in `TaskUpdate` |
| REQ-WFT-API-007 | The API must offer the caller's own task queue and the caller's pending review / approval queue | Planned | `GET /tasks`, `GET /task-reviews` and `GET /task-approvals` return all tenant rows |
| REQ-WFT-API-008 | A reference to a missing or foreign linked record must return a 4xx response, never a 500 | Planned | Only the definition (`400 Invalid workflow definition`) and the assignee (`400 Invalid assignee`) are looked up; the other link IDs are not |

---

## 6. Frontend Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-WFT-FE-001 | The My Work screen must show the signed-in user's tasks with summary cards and filters | Built | `MyWorkPage.tsx` — assigned to the signed-in user (or everyone), cards, tabs and filters |
| REQ-WFT-FE-002 | The Approvals screen must list items awaiting the user's review or approval and allow approve, reject and request-changes | Built | `ApprovalsPage.tsx` — decisions through `POST /tasks/{id}/approvals` with comments |
| REQ-WFT-FE-003 | The Workflow Runs screen must list runs with workflow, entity, financial year, dates and status | Partial | `WorkflowRunsPage.tsx` — raw UUIDs |
| REQ-WFT-FE-004 | A Tasks screen and a task detail view must exist | Planned | No page or route |
| REQ-WFT-FE-005 | Users must be able to create, start, complete, reassign and comment on a task from the UI | Partial | Create, start, complete, hold, cancel (`createTask`, `updateTask`); no reassign or comment |
| REQ-WFT-FE-006 | Every screen must show loading, empty and error states using the shared primitives | Partial | My Work and Approvals use `QueryState`; Workflow Runs does not |
| REQ-WFT-FE-007 | Entity, workflow, financial-year and user columns must show names, not UUIDs | Partial | My Work and Approvals show entity and user names; Workflow Runs shows raw ids |
| REQ-WFT-FE-008 | The screens must be reachable by hash route and from the sidebar "Work" group | Built | `frontend/src/App.tsx`, `frontend/src/app/navigation.ts` |
| REQ-WFT-FE-009 | The screens must follow root `DESIGN.md` and the mock screens `13.1 approvals` and `13.5 my-work` | Built | My Work and Approvals follow the mocks with the shared primitives; Workflow Runs is on the `Page` frame |

---

## 7. Security, Tenancy and Audit Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-WFT-SEC-001 | Every route must require an authenticated user | Built | `get_tenant_context` depends on `get_current_user` |
| REQ-WFT-SEC-002 | Creating definitions and runs must be limited to tenant administrators | Built | `require_admin` |
| REQ-WFT-SEC-003 | A user must not review or approve a task they created or are assigned to | Planned | No check; root `SECURITY.md` "Known gaps" |
| REQ-WFT-SEC-004 | Reviewing and approving must require a checker role or permission | Planned | Any member may post |
| REQ-WFT-SEC-005 | Creator, reviewer and approver identity must come from the session, never from the request body | Built | `work.py`; `backend/tests/test_security_hardening.py` |
| REQ-WFT-SEC-006 | Updating a task must be limited to its assignee, its creator or an administrator | Planned | Any member may `PATCH` |
| REQ-WFT-SEC-007 | Approval must be rejected while a required review is not approved | Planned | No ordering check |
| REQ-WFT-TEN-001 | Every query must filter on the caller's tenant | Built | All eleven `select` statements in `work.py` |
| REQ-WFT-TEN-002 | A record of another tenant must be indistinguishable from a missing record (404) | Built | `get_task_or_404`, `get_workflow_run` |
| REQ-WFT-TEN-003 | A row must never reference a record of another tenant | Partial | Only the run-to-definition link and the task assignee's membership are checked |
| REQ-WFT-AUD-001 | Review and approval records must be append-only | Partial | No update or delete route; no database protection; rows cascade with the task |
| REQ-WFT-AUD-002 | Task changes must be traceable to a user and a time | Planned | No history; `updated_at` only |
| REQ-WFT-AUD-003 | Review, approval, reassignment and status changes must emit audit events once the central audit service exists | Planned | `backend/app/audit/*` are placeholders |

---

## 8. Testing and Documentation Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| REQ-WFT-TEST-001 | Model tests must cover the five models | Built | `backend/tests/test_work_models.py` (5 tests) |
| REQ-WFT-TEST-002 | Tests must prove actor identity is taken from the session | Built | Two tests in `backend/tests/test_security_hardening.py` |
| REQ-WFT-TEST-003 | API tests must cover every route, including validation and error codes | Partial | Five tests in `backend/tests/test_compliance_work_api.py` call `update_task`, `create_task_approval`, `list_all_task_reviews` and `list_all_task_approvals` directly with a fake session; no HTTP-level test |
| REQ-WFT-TEST-004 | Tenant-isolation tests must cover reads, writes and linked IDs | Planned | No `test_work_tenant_isolation.py` |
| REQ-WFT-TEST-005 | Maker-checker and transition rules must be covered by tests | Planned | Rules not built |
| REQ-WFT-TEST-006 | Frontend tests must cover the three screens | Planned | None |
| REQ-WFT-DOC-001 | The spec folder must hold the 12 standard documents | Built | This folder |
| REQ-WFT-DOC-002 | The maker-checker gap must stay listed in root `SECURITY.md` until it is closed | Built | `SECURITY.md` "Known gaps" |

---

## 9. Summary

| Group | Built | Partial | Planned | Total |
|---|---|---|---|---|
| Database (`DB`) | 3 | 1 | 4 | 8 |
| Backend (`BE`) | 4 | 2 | 7 | 13 |
| API (`API`) | 3 | 1 | 4 | 8 |
| Frontend (`FE`) | 1 | 3 | 5 | 9 |
| Security (`SEC`) | 3 | 0 | 4 | 7 |
| Tenancy (`TEN`) | 2 | 1 | 0 | 3 |
| Audit (`AUD`) | 0 | 1 | 2 | 3 |
| Testing (`TEST`) | 2 | 1 | 3 | 6 |
| Documentation (`DOC`) | 2 | 0 | 0 | 2 |
| **Total** | **20** | **10** | **29** | **59** |

Of the seven master-plan deliverables, tasks, assignments, review and approvals are built as storage and CRUD; maker-checker, workflow transitions and SLA tracking are not built. Acceptance criteria are in [ACCEPTANCE.md](ACCEPTANCE.md); the security rules behind the `SEC`, `TEN` and `AUD` groups are explained in [SECURITY.md](SECURITY.md).
