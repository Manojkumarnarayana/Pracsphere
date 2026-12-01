# PR-016-workflow-tasks — CHECKLIST.md

## 1. Purpose

This is the implementation checklist for the Workflow & Tasks batch. A box is ticked only where the item was verified by opening the source file in the working tree (existence and static content). Items that need a command to be run, a browser to be opened or a person to sign off are left open, as are items that are not implemented.

---

## 2. Database and Migration

- [x] `backend/migrations/versions/0016_workflow_tasks.py` exists with `revision = "0016_workflow_tasks"` and `down_revision = "0015_compliance_calendar_reminders"`
- [x] `upgrade()` creates `workflow_definitions`, `workflow_runs`, `work_tasks`, `task_reviews`, `task_approvals`
- [x] Every table has `tenant_id` (not null, FK `tenants.id` `ON DELETE CASCADE`) and an `ix_<table>_tenant_id` index
- [x] Link columns have foreign keys with the documented `ondelete` rules (20 foreign keys)
- [x] 18 indexes are created with explicit names
- [x] `downgrade()` drops the five tables in reverse order
- [x] `0017_mca_form_engine` revises `0016_workflow_tasks`, and no later revision alters the five tables
- [ ] `alembic upgrade head` executed and output captured
- [ ] Downgrade and re-upgrade executed on a scratch database
- [ ] Unique constraint on `workflow_definitions (tenant_id, code, version)`
- [ ] Controlled vocabulary for status, priority and decision columns
- [ ] Indexes on `created_by_user_id`, `reviewer_user_id`, `approver_user_id`; composite queue indexes
- [ ] `work_task_history` table
- [ ] Workflow step storage

---

## 3. Models and Schemas

- [x] `WorkflowDefinition` in `backend/app/models/workflow_definition.py`
- [x] `WorkflowRun` in `backend/app/models/workflow_run.py`
- [x] `WorkTask` in `backend/app/models/work_task.py`
- [x] `TaskReview` in `backend/app/models/task_review.py`
- [x] `TaskApproval` in `backend/app/models/task_approval.py`
- [x] The five classes are imported in `backend/app/models/__init__.py`
- [x] Model columns match the migration columns (compared by reading both)
- [x] `backend/app/schemas/work.py` defines create and read schemas for definitions, runs, tasks, reviews and approvals, plus `TaskUpdate`
- [ ] Status and priority fields typed as enumerations instead of free `str`
- [ ] Actor fields (`created_by_user_id`, `reviewer_user_id`, `approver_user_id`) removed from the create schemas
- [ ] `review_status` and `approval_status` removed from `TaskUpdate` and `TaskCreate`
- [x] `TaskRead` exposes `created_at` and `updated_at`; `TaskReviewRead` and `TaskApprovalRead` expose `created_at`
- [ ] `created_at` / `updated_at` exposed in the definition and run read schemas (and `updated_at` for reviews and approvals)

---

## 4. API

- [x] `backend/app/api/v1/work.py` declares 15 routes (2 definition, 3 run, 4 task, 3 review, 3 approval — including tenant-wide `GET /task-reviews` and `GET /task-approvals`)
- [x] `work_router` is included in `backend/app/api/router.py` with `settings.api_prefix`
- [x] Every handler depends on `get_tenant_context`
- [x] Every `select` filters on the caller's tenant (`tenant_id == context.tenant.id`, or `TenantMembership.tenant_id` in `require_tenant_member`)
- [x] `create_workflow` and `create_workflow_run` call `require_admin`
- [x] `create_workflow_run` rejects a definition outside the tenant with `400`
- [x] `create_task`, `create_task_review`, `create_task_approval` take the actor from `context.user.id`
- [x] Review and approval creation mirror the status on the task in the same commit
- [x] Task assignee validated against active tenant membership on create and on assignee change (`require_tenant_member`, `400 Invalid assignee`)
- [x] `update_task` sets `completed_at` for `COMPLETED` / `DONE` / `CLOSED` and clears it on reopen when `completed_at` is not supplied
- [ ] Other linked IDs (entity, financial year, compliance item, document request, run) validated against the tenant
- [ ] Pagination on the seven list routes
- [ ] Update / deactivate route for definitions; update route for runs
- [ ] Transition route with an allowed-transition table
- [ ] Task history route
- [ ] "My tasks" and caller-specific "pending decisions" queue routes (the existing `/task-reviews` and `/task-approvals` are tenant-wide)
- [ ] Handled error (4xx) for unknown linked IDs and for explicit `null` on required fields

---

## 5. Maker-Checker, Transitions and SLA

- [x] Review and approval can be recorded as separate rows per task
- [x] Reviewer and approver identity cannot be supplied by the client
- [ ] Self-review and self-approval blocked (creator and assignee)
- [ ] Checker role or permission required to review and approve
- [ ] Review and approval status changeable only through a decision row
- [ ] Review-before-approval ordering enforced
- [x] Decision timestamps set by the server when the client omits them and the status is in `DECISION_STATUSES`
- [ ] Decision timestamps always set by the server (client value ignored)
- [ ] Task and run status transitions controlled
- [ ] `sla_due_at` computed; overdue and breached tasks identified
- [ ] `backend/app/workflows/engine.py`, `transitions.py`, `approvals.py`, `definitions.py` implemented (currently placeholders)
- [ ] "Known gaps" entry in root `SECURITY.md` closed by the team

---

## 6. Audit

- [x] Review and approval rows carry the acting user and have no update or delete route
- [ ] Task history written for status, assignment, due-date, priority and decision changes
- [ ] Audit events emitted (blocked on a central audit service; `backend/app/audit/*` are placeholders)
- [ ] Actor recorded for definition and run creation

---

## 7. Frontend

- [x] `frontend/src/api/work.ts` exports `listTasks`, `listWorkflowRuns`, `listWorkflows`, `listAllTaskApprovals`, `listAllTaskReviews`, `createTask`, `updateTask`, `createTaskApproval`, `createTaskReview`
- [x] `MyWorkPage.tsx` is wired to `listTasks` (not a `PendingScreen` placeholder)
- [x] `ApprovalsPage.tsx` is wired to `listTasks`, `listAllTaskApprovals` and `createTaskApproval`
- [x] `WorkflowRunsPage.tsx` is wired to `listWorkflowRuns` (not a `PendingScreen` placeholder)
- [x] Hash routes `#work/my-work`, `#work/approvals`, `#work/workflow-runs` are in `staticRoutes` in `frontend/src/App.tsx`
- [x] Sidebar group `work` with three children is in `frontend/src/app/navigation.ts`
- [x] My Work scoped to the signed-in user (with an "Everyone" option)
- [x] API client functions for create, update, review and approval routes
- [x] Task actions: create, start, complete, hold, cancel
- [ ] Task actions: reassign, comment
- [x] Approval actions: approve, reject, request changes
- [ ] Tasks screen and task detail
- [ ] Workflow definition screen and run detail
- [ ] Names instead of UUIDs in Workflow Runs (done on My Work and Approvals)
- [x] Loading, empty and error states through `QueryState` and `useTenantQuery` on My Work and Approvals
- [x] Shared `ui` primitives and root `DESIGN.md` layout applied on My Work and Approvals
- [x] Summary cards and filters match the mock prompts `my-work.md` and `approvals.md`
- [ ] Permission-aware controls
- [ ] `npx tsc --noEmit` and `npm run build` executed and output captured

---

## 8. Tests

- [x] `backend/tests/test_work_models.py` exists with five model tests
- [x] `backend/tests/test_security_hardening.py` holds two actor-identity tests for review and approval
- [x] `backend/tests/test_compliance_work_api.py` holds five direct-call tests for `update_task`, `create_task_approval`, `list_all_task_reviews` and `list_all_task_approvals`
- [ ] `pytest` executed and output captured
- [ ] HTTP-level API tests for all 15 routes
- [ ] Tenant-isolation tests
- [ ] Authorization and maker-checker tests
- [ ] Transition and SLA tests
- [ ] Migration upgrade / downgrade test
- [ ] Frontend unit tests and a navigation smoke test for the work routes
- [ ] Manual smoke script in [TESTING.md](TESTING.md) run and recorded

---

## 9. Documentation

- [x] The 12 standard documents exist in this folder
- [x] `BATCH_STATUS.md` (original generator validation steps) is kept
- [x] Mock screens `13.1 approvals.png` and `13.5 my-work.png` and their prompts are referenced
- [x] Maker-checker gap is described consistently with root `SECURITY.md`
- [ ] Documents updated when the planned items above are delivered

---

## 10. Acceptance

- [ ] All criteria in [ACCEPTANCE.md](ACCEPTANCE.md) checked
- [ ] Evidence captured
- [ ] Sign-off table completed

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
