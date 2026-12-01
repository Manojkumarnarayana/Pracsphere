# PR-016-workflow-tasks — FRONTEND.md

## 1. Purpose

The work screens as they exist in `frontend/src` on 2026-10-03, mapped against mocks `13.5 my-work.png` and `13.1 approvals.png`. Visual rules are in root `DESIGN.md`. The screens were checked with a mocked API (screenshots), not against a live backend.

---

## 2. Routes and navigation

| Hash | Component | State |
|---|---|---|
| `#work/my-work` | `MyWorkPage` | Built |
| `#work/approvals` | `ApprovalsPage` | Built |
| `#work/workflow-runs` | `WorkflowRunsPage` | Partial (read-only list on the `Page` frame) |

Sidebar group `work`. There is still no separate Tasks page or task detail route; tasks are worked from My Work.

---

## 3. API client — `frontend/src/api/work.ts`

Reads: `listWorkflows`, `listWorkflowRuns`, `listTasks`, `listAllTaskApprovals` (`GET /task-approvals`), `listAllTaskReviews` (`GET /task-reviews`). Writes: `createTask` (`POST /tasks`), `updateTask` (`PATCH /tasks/{id}`), `createTaskApproval` (`POST /tasks/{id}/approvals`), `createTaskReview` (`POST /tasks/{id}/reviews`; no screen calls it yet). `WorkTask` now includes `created_at` / `updated_at`.

---

## 4. Shared helpers — `pages/work/components/taskShared.tsx`

`isTaskClosed` (COMPLETED, DONE, CLOSED, CANCELLED), `isTaskOverdue`, `displayTaskStatus` (OVERDUE when open and past due, else the stored status), `TASK_STATUSES` (OPEN, IN_PROGRESS, OVERDUE, ON_HOLD, COMPLETED, CANCELLED; OVERDUE is derived, never stored), `useMemberNames` (names from `GET /access/members`), `CreateTaskModal` (title, type, module, company, assignee, due date, priority, notes; `defaults` pre-fill and fix fields, for example the compliance item a task is created from or `approval_status: PENDING` for an approval request). Title is required (empty or whitespace: "Title is required") and capped at 200 characters; Type and Module carry helper text because they overlap. Priority, type and module option lists are UI vocabularies; the API stores any string.

---

## 5. Screens

### 5.1 My Work — `MyWorkPage.tsx` (mock 13.5)

- Scope: "Assigned to me" (tasks assigned to the signed-in user, `GET /auth/me`, plus approvals and reviews pending on anyone, because the API has no named approver) or "Everyone".
- Cards: Due Today, Due This Week, Overdue, Reviews Pending.
- Tabs: All, My Tasks, Pending Approvals, Pending Reviews, Document Requests (`task_type` DOCUMENT or a `document_request_id`).
- Filters (each Select has an `aria-label` "Filter by …"): due date bucket (Overdue, Today, Next 7 days, Later, No due date), priority (High, Normal, Low, then any other stored value), module, entity (popup sized to the full company name), status (all of `TASK_STATUSES`, matched against `displayTaskStatus`; Completed and Cancelled include closed tasks, which the list otherwise hides).
- Table: task, type, entity, related compliance (link to the checklist), due date, priority, status (Overdue when past due), owner; actions Start (OPEN → IN_PROGRESS), Complete, Put on hold, Cancel, Open in approvals. Task, entity and related compliance truncate with an ellipsis and show the full text in a tooltip, so long values never push Owner and Actions off-screen.
- Rail: "Today & Overdue" (both buckets, matching the Due Today and Overdue cards), next seven days.
- Charts and lists: open tasks by status, by priority, by module, recent completions.
- Actions: New Task (assigned to me by default), Open Calendar, Approvals.

### 5.2 Approvals — `ApprovalsPage.tsx` (mock 13.1)

- Rows: tasks whose `approval_status` is not `NOT_REQUIRED`, pending first, with the latest decision from `/task-approvals`.
- Cards: Pending, Due Today (today or overdue), Changes Requested, Approved This Month (by decision time).
- Charts: by status, by type (module or task type), pending due per day this week.
- Filters: type, entity, status, search.
- Table: type, entity, item (link to the compliance item when linked), submitted by, submitted, due date, status, last decision, comments, actions Approve / Reject / Request changes.
- A decision opens a modal; comments are required for Reject and Request changes. The server records the decision against the signed-in user and sets the task's `approval_status`.
- New Approval creates a task with `approval_status: PENDING` and type APPROVAL.
- Not built: risk / validation column (no backend source), reviewer filter (no named reviewer).

### 5.3 Workflow Runs — `WorkflowRunsPage.tsx`

Read-only run list on the `Page` frame.

---

## 6. State and caching

`useTenantQuery` keys `['work', 'tasks']`, `['work', 'task-approvals']`, `['compliance', 'items']`, `['access', 'members']`, `['entities']`; the current user from `useQuery(['me'])`. Writes invalidate `['tenant']`.

---

## 7. Loading, empty and error states

`QueryState` around the tables and status chart; empty text "Nothing here. You are all caught up." (My Work with no filter active) or "No tasks match your filters" with a Clear filters button (any My Work filter active), and "No approval requests yet". Write failures show the API detail. Workflow Runs has no error state (PR-058 low finding).

---

## 8. Permission-aware UI

Not role-gated, matching the server: any tenant member may create, update and decide on tasks. Maker-checker is not enforced (see README known gaps).

---

## 9. Mapping to mock screens

| Mock | Route | Coverage |
|---|---|---|
| `13.5 my-work.png` | `#work/my-work` | Built; progress column omitted (no progress field) |
| `13.1 approvals.png` | `#work/approvals` | Built; risk / validation and reviewer omitted |

---

## 10. Design-system usage and accessibility

`Page`, `StatCard`, `FilterBar`, `SectionCard` / `CardLink`, `DonutChart`, `StatusTag` (CHANGES_REQUESTED tone added), `QueryState`; antd `Tabs`, `Modal`. Every icon-only action has an `aria-label` naming the task.

---

## 11. Gaps against target

1. No Tasks list or task detail page; no comments or reassignment UI.
2. No review screen using `createTaskReview`.
3. No workflow definition or run management UI.
4. No component or browser tests.
