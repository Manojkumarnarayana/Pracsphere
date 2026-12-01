# As-Built: Work (Tasks / Todos, Recurring, Approvals, All Workspaces)

Status: As-built (SPEC-033, 2026-10-08)

## 1. Purpose and source of truth

Documents four single-page top-level sections implemented together in one package: `/tasks` (mock 22), `/recurring` (mock 23), `/approvals` (mock 24) and `/all-workspaces` (mock 08).

| Layer | Path |
|---|---|
| Backend package | `backend/app/modules/work_screens/` (`models.py`, `schemas.py`, `router.py`, `service.py`, `constants.py`) |
| Reused engines | `backend/app/modules/office_core/` (`Task`, `OfficeCoreService.create_task/update_record`), `backend/app/modules/office_operations/` (`RecurringDefinition`, `RecurringOccurrence`, `ApprovalRequest/Stage/StageApprover`, `OfficeOperationsService`), `backend/app/modules/identity_access/` (`Workspace`, `Membership`, `User`) |
| Migration | `backend/migrations/versions/20261008_work_screens.py` (`work_0001`, down_revision `20260927_0030`) |
| Frontend | `frontend/web/src/domains/work/` (`index.ts`, `tasks.tsx`, `recurring.tsx`, `approvals.tsx`, `workspaces.tsx`, `SettingsPanel.tsx`, `shared.tsx`) |
| Tests | `backend/tests/test_work_screens.py` (10 tests, no DB-backed tests) |
| Audit doc | `docs/mockscreen-wiring/work.md` |

The empty stub packages `backend/app/modules/tasks`, `recurring`, `approvals` are untouched; all code lives in `work_screens`. The "All Workspaces" part is a directory over `identity_access` data and does not introduce workspace records (workspace creation uses the existing `POST /identity/workspaces`).

## 2. Scope model

* Organization scoped views (active organization from `X-Organization-ID`, else primary organization). Tasks, recurring definitions and approval requests remain in their workspace-scoped office tables; every list/summary query joins `workspaces` and filters `workspaces.organization_id = active org` (RLS also bound by `authorize()`). The lists are NOT filtered by workspace membership (any caller with the read key sees all organization rows), unlike the workspace directory (see below).
* Writes (create/update task, create/update/generate recurring, create/decide approval) require a `workspace_id` in the body, which must be a workspace of the active organization (`ensure_workspace_in_organization`), then delegate to the existing office services, which enforce workspace-level RBAC (`office.task.manage`, `office.recurring.manage`, `office.approval.manage|decide`), assignee membership validation and OFFICE workspace rules. The UI picker lists the caller's ACTIVE OFFICE workspaces.
* New records (templates, delegations, rules, settings, favorites, approval meta) use `OrganizationScreenMixin`: `organization_id NOT NULL`, RLS, `workspace_id` NULL except `work_approval_meta` (which records the request's workspace).
* Link to existing office tables: `work_approval_meta.request_id` -> `office_approval_requests.id` (1:1, cascade). Nothing else references office tables by FK.
* All Workspaces: `GET /workspace-directory/overview` lists workspaces of the active organization where the caller has an ACTIVE membership or is `owner_user_id`.

## 3. Screens and routes

Single-page sections: the first module (`main`) renders at the bare path; other modules at `/<section>/<key>`.

### 3.1 `/tasks` (section key `tasks`)

| Tab key | Label | Shows |
|---|---|---|
| `main` | Overview | 5 KPI cards (`/tasks/summary`), My Tasks table (search/status/priority/sort/add/row actions/bulk complete), month calendar, status donut, tasks by workspace, quick actions |
| `my-tasks` | My Tasks | `GET /tasks/items?mine=true` |
| `all-tasks` | All Tasks | `GET /tasks/items` + KPIs |
| `by-workspace` | By Workspace | workspace bars select a workspace filter |
| `by-priority` | By Priority | KPI per priority, segmented filter |
| `calendar` | Calendar View | `GET /tasks/calendar?month=YYYY-MM` |
| `templates` | Templates | `/tasks/templates` CRUD; "Use" prefills the New Task drawer |

### 3.2 `/recurring` (section key `recurring`)

| Tab key | Label | Shows |
|---|---|---|
| `main` | Overview | KPIs (total, active, paused, inactive, executions this month vs last), table, upcoming (next 5 ACTIVE), frequency donut, 30-day execution history |
| `all-recurring` | All Recurring | `GET /recurring/items`; row actions edit (name/status/end/owner), pause, resume, run now, occurrence history modal |
| `by-workspace` | By Workspace | grouping by workspace |
| `by-frequency` | By Frequency | grouping by derived frequency bucket |
| `upcoming` | Upcoming | `GET /recurring/items?upcoming_days=` |
| `templates` | Templates | `/recurring/templates` CRUD; "Use" prefills the create form |
| `settings` | Settings | `GET/PUT /recurring/settings` |

### 3.3 `/approvals` (section key `approvals`)

| Tab key | Label | Shows |
|---|---|---|
| `main` | Overview | KPIs incl. awaiting my action, pending table, workflow explainer panel (static UI copy), requests by type donut, 30-day trend, recent activity, quick actions |
| `pending` | Pending | `GET /approvals/items?status=PENDING`; bulk approve/reject of selected rows |
| `my-approvals` | My Approvals | `GET /approvals/items?mine=true` |
| `all-requests` | All Requests | `GET /approvals/items`; detail drawer with stages and approver decisions; Approve/Reject with comment; new request drawer (1-2 stages in UI) |
| `delegations` | Delegations | `/approvals/delegations` CRUD |
| `workflow-rules` | Workflow Rules | `/approvals/rules` CRUD |
| `settings` | Settings | `GET/PUT /approvals/settings` |

### 3.4 `/all-workspaces` (section key `all-workspaces`)

| Tab key | Label | Shows |
|---|---|---|
| `grid` | Grid View | workspace cards (type colour, blurb text, project/task/member counts, up to 4 member avatars, favourite star, open arrow), "Create New Workspace" card -> `POST /identity/workspaces`, search, sort (custom/name/recent/usage/created), favourites filter, overview donut, recent activity, quick actions linking to Projects, Service, Tasks, Recurring |
| `list` | List View | dense table, optional archived |
| `activity` | Activity | cross-workspace feed with kind filter (`GET /workspace-directory/activity`) |

## 4. Entities

New tables (all with standard screen columns: id, created_at, updated_at, version, soft delete, audit users, organization_id, workspace_id):

| Table | Columns / constraints |
|---|---|
| `work_task_templates` | name (req), description, title_template (req), default_priority (LOW/NORMAL/HIGH/URGENT, default NORMAL), estimated_minutes, checklist (text), status ACTIVE/ARCHIVED |
| `work_recurring_templates` | name, description, target_type TASK/JOB/SERVICE_TICKET (TASK), title_template, frequency DAILY/WEEKLY/MONTHLY (MONTHLY), interval 1-365, default_priority, checklist, status ACTIVE/ARCHIVED |
| `work_approval_meta` | request_id (FK `office_approval_requests`, unique), request_type (text <=40, default OTHER), priority LOW/MEDIUM/HIGH (MEDIUM), amount numeric(14,2), due_at |
| `work_approval_delegations` | delegator_user_id, delegate_user_id (FK users), starts_on (req), ends_on, request_type, reason, status ACTIVE/REVOKED; index (organization_id, status) |
| `work_approval_rules` | name, description, request_type, min_amount, max_amount, stage_names (comma text, default "Review"), approval_mode SEQUENTIAL/PARALLEL, escalate_after_hours 1-10000, status ACTIVE/INACTIVE |
| `work_settings` | section (tasks/recurring/approvals), data JSONB; unique (organization_id, section) |
| `work_workspace_favorites` | user_id (FK users), is_pinned (true); unique (organization_id, user_id, workspace_id) |

Existing entities used (not changed): `office_tasks` (status TODO, IN_PROGRESS, BLOCKED, DONE, CANCELLED; priority LOW/NORMAL/HIGH/URGENT; reference_code, assignee, due_at, project/job/ticket links), `office_recurring_definitions` (status ACTIVE/PAUSED/ENDED/ARCHIVED; frequency DAILY/WEEKLY/MONTHLY + interval, weekdays, day_of_month, target_type TASK/JOB/SERVICE_TICKET) and `office_recurring_occurrences` (status GENERATED/FAILED/...), `office_approval_requests` (status PENDING/APPROVED/REJECTED/CANCELLED, current_stage_order), `office_approval_stages` (mode ANY/ALL), `office_approval_stage_approvers`.

Request types for approvals: `REQUEST_TYPES` = LEAVE, PROCUREMENT, EXPENSE, HR, LEGAL_REVIEW, BUDGET, VENDOR, IT_ACCESS, OTHER (used as defaults in settings; the API stores any text <=40 chars).

Settings defaults (validated by key and type; unknown key -> 422 `UNKNOWN_SETTING`, wrong type -> 422 `INVALID_SETTING`):

| Section | Keys (default) |
|---|---|
| tasks | default_priority (NORMAL), reminder_before_hours (24), show_completed_by_default (false) |
| recurring | numbering_prefix (REC), default_frequency (MONTHLY), missed_run_policy (RUN_LATEST), skip_holidays (true), notify_before_hours (24), notify_on_failure (true) |
| approvals | numbering_prefix (APR), default_priority (MEDIUM), reminder_after_hours (24), escalate_after_hours (72), notify_on_decision (true), request_types (list of strings) |

## 5. API endpoints

All under `/api/v1`, organization scope. Reads use existing keys `office.task.read`, `office.recurring.read`, `office.approval.read`; other keys below.

### 5.1 Tasks (`/tasks`)

| Method / path | Permission | Notes |
|---|---|---|
| `GET /tasks/summary` | `office.task.read` | KPIs and breakdowns (6.1) |
| `GET /tasks/items` | `office.task.read` | filters `q` (title or reference code), `status` (OPEN, IN_PROGRESS, COMPLETED, OVERDUE, BLOCKED, CANCELLED; case-insensitive), `priority` (LOW/NORMAL/HIGH/URGENT else 422), `workspace_id`, `mine`, `sort` (due_at, created_at, title, priority, status, workspace; `-` prefix desc; default due_at nulls last), `limit` 1-200 (default 20), `offset` |
| `GET /tasks/calendar?month=YYYY-MM` | read | up to 1000 tasks with due date in month; 422 `INVALID_MONTH` |
| `POST /tasks/items` | read key to resolve workspace, then office service | body = `TaskCreate` (title, description, job_id, ticket_id, project_id, priority, assigned_to_user_id, start_at, due_at) + `workspace_id`; returns office `TaskRead` |
| `PATCH /tasks/items/{id}` | same | `TaskUpdate` + `workspace_id` |
| `GET /tasks/settings`, `PUT /tasks/settings` | `office.work_setting.read` / `.manage` | PUT merges validated keys into stored data |
| `/tasks/templates` CRUD (+`/stats`, `/{id}/restore`) | `office.task_template.*` | CRUD kit |

### 5.2 Recurring (`/recurring`)

| Method / path | Permission | Notes |
|---|---|---|
| `GET /recurring/summary` | `office.recurring.read` | |
| `GET /recurring/items` | read | filters `q` (name), `status` (INACTIVE = ENDED or ARCHIVED), `frequency` (DAILY, WEEKLY, MONTHLY, QUARTERLY, HALF_YEARLY, YEARLY, CUSTOM; else 422 `INVALID_FREQUENCY`), `workspace_id`, `upcoming_days` (ACTIVE with next run within N days), `sort` (next_run_at, name, created_at, status, workspace) |
| `GET /recurring/items/{id}/occurrences` | read | up to 50 newest; 404 `RECURRING_NOT_FOUND` |
| `POST /recurring/items` | office service (workspace RBAC) | body `RecurringCreate` + `workspace_id`; returns id, workspace_id, status, next_run_at |
| `PATCH /recurring/items/{id}` | same | `RecurringUpdate` + `workspace_id` |
| `POST /recurring/items/{id}/pause`, `/resume` | same | body `{workspace_id}`; sets status PAUSED / ACTIVE through `update_recurring` |
| `POST /recurring/items/{id}/generate` | same | `generate_occurrence` (run now) |
| `GET/PUT /recurring/settings` | `office.work_setting.*` | |
| `/recurring/templates` CRUD | `office.recurring_template.*` | |

### 5.3 Approvals (`/approvals`)

| Method / path | Permission | Notes |
|---|---|---|
| `GET /approvals/summary` | `office.approval.read` | |
| `GET /approvals/activity?limit=` | read | merged submitted and decided events |
| `GET /approvals/items` | read | filters `q` (title), `status` (PENDING/APPROVED/REJECTED/CANCELLED), `request_type`, `priority`, `workspace_id`, `mine` (caller is an approver in any stage), `sort` (created_at, title, status, workspace, due_at, request_type; default `-created_at`) |
| `GET /approvals/items/{id}` | read | adds `stages[]` with approvers and decisions; 404 `APPROVAL_NOT_FOUND` |
| `POST /approvals/items` | office service | body: `workspace_id`, `title`, `description`, `request_type`, `priority`, `amount` (>=0), `due_at`, `stages` (1-10, each `{name, mode ANY|ALL, approver_user_ids}`); creates the office request then a `work_approval_meta` row in a second transaction |
| `POST /approvals/items/{id}/decide` | office service | body `{workspace_id, decision APPROVED|REJECTED, comment}` |
| `GET/PUT /approvals/settings` | `office.work_setting.*` | |
| `/approvals/delegations` CRUD | `office.approval_delegation.*` | delegator defaults to caller; `ends_on` < `starts_on` -> 422 `INVALID_DATE_RANGE` (on create) |
| `/approvals/rules` CRUD | `office.approval_rule.*` | |

### 5.4 Workspace directory (`/workspace-directory`)

| Method / path | Permission | Notes |
|---|---|---|
| `GET /workspace-directory/overview` | `office.workspace_directory.read` | `q`, `sort` (name, recent, usage, created, custom), `favorites_only`, `include_archived`; returns `totals` and `items` |
| `GET /workspace-directory/activity?limit=` | read | up to 100 events |
| `GET /workspace-directory/people?q=` | read | active organization members, up to 100 |
| `PUT /workspace-directory/favorites/{workspace_id}`, `DELETE ...` | read key (per-user preference) | 204; 404 `WORKSPACE_NOT_FOUND` for other organizations |

### 5.5 Permissions

New keys (registered by the migration, `read|create|update|delete|manage` each): `office.task_template`, `office.recurring_template`, `office.approval_delegation`, `office.approval_rule`, `office.work_setting`, `office.workspace_directory`. Existing `office.task.read`, `office.recurring.read`, `office.approval.read` are re-registered idempotently and granted to the organization roles for read only. Admin roles (workspace_admin, workspace_manager, organization_admin) get all new keys; member roles get read of the new keys only. Writes to tasks, recurring and approvals depend on workspace-level keys of the office modules, not on org-level grants.

## 6. Business rules

### 6.1 Tasks (derived)
* Display status: a task with status TODO, IN_PROGRESS or BLOCKED and `due_at` in the past is OVERDUE; otherwise TODO -> OPEN, DONE -> COMPLETED, others unchanged. The status filter uses the same logic (OPEN = TODO and not overdue; IN_PROGRESS = in progress and not overdue; COMPLETED = DONE).
* Summary: counts in buckets OPEN, IN_PROGRESS, COMPLETED, OVERDUE, BLOCKED, CANCELLED (BLOCKED and CANCELLED shown only if non-zero); `due_this_week` = open-status tasks due from now to +7 days; `new_this_week` = created in last 7 days; by workspace (name) and by priority. All counts cover all tasks of the organization (not only the caller's).
* Calendar shows due dates only; overdue flag per item. No meeting or deadline sources.
* Create/update, validation and status transitions are those of `OfficeCoreService`; the screen's "cancel / reopen / start / done" actions are PATCH status changes.

### 6.2 Recurring (derived and delegated)
* The engine stores DAILY/WEEKLY/MONTHLY + interval; the display bucket (`frequency_label`) is: MONTHLY interval 1 -> MONTHLY, 3 -> QUARTERLY, 6 -> HALF_YEARLY, 12 -> YEARLY, any other MONTHLY interval -> CUSTOM; DAILY/WEEKLY interval 1 -> DAILY/WEEKLY, other intervals -> CUSTOM. Quarterly and yearly are therefore created as MONTHLY with interval 3 or 12; "Custom" cannot be selected on create.
* Summary: counts by status (inactive = ENDED + ARCHIVED), `new_this_month`, executions this month and last month (occurrences with status GENERATED by `scheduled_for`), frequency distribution, workspace distribution, 30-day history of GENERATED (success) and FAILED occurrences per day, next 5 ACTIVE definitions. List item adds `last_run_at` (max scheduled_for of GENERATED occurrences) and `execution_count`.
* Run now creates an occurrence and the target record via `OfficeOperationsService.generate_occurrence`. Recurring settings (missed_run_policy, skip_holidays, notify flags, numbering_prefix) are stored but not read by the engine.

### 6.3 Approvals (derived and delegated)
* `awaiting_me`: PENDING request whose current stage has an approver row for the caller with no decision. `mine`: caller appears as approver on any stage of the request.
* Request type, priority, amount and due date exist only in `work_approval_meta`; requests created outside this screen have no meta row and display type OTHER, priority MEDIUM, no amount/due.
* Decision (APPROVED/REJECTED) is processed entirely by `OfficeOperationsService.decide_approval` (stage modes ANY/ALL, advancing stages, completion). There is no CHANGES_REQUESTED state. Approval "number" shown in the UI (#1001 style) is a display index, not stored.
* Delegations, workflow rules and approval settings are stored and managed, but `create_approval` and `decide_approval` do not consult them (no auto-routing, delegate approval, threshold selection or escalation).
* Summary: counts by status, awaiting_me, new this week, by request type (meta type, else OTHER), 30-day trend of submitted, approved (by `completed_at`), rejected. Activity feed merges request submissions and approver decisions, newest first.

### 6.4 Settings
`PUT` accepts a partial `data` object; only known keys with matching types (bool, int, list of strings, or string of 1-200 chars) are accepted; stored values are merged over existing and returned merged over defaults with `defaults`. Version increments on update.

### 6.5 Workspace directory
* Visibility: ACTIVE membership or ownership; archived hidden unless `include_archived`.
* Item counts: projects, tasks, service tickets, jobs (office tables by `workspace_id`), ACTIVE members; first 4 members by join date; `last_activity_at` = latest `updated_at` among tasks, projects, tickets, jobs of the workspace; `is_favorite` per caller.
* Sorts: `recent` by last activity, `usage` by sum of project+task+job+ticket counts, `created`, `custom` (favourites first then name), default name.
* Activity feed: per source (task, project, ticket, job) the latest `limit` rows by `updated_at`, plus approval requests; "New <kind> added" when `updated_at` is within 5 s of `created_at`, else "<Kind> updated"; approvals "Approval <status>". It is derived from `updated_at`, not an event log.
* Favorites: PUT inserts (or revives a soft-deleted row); DELETE removes the row (hard delete). Storage is per user and organization.
* Totals returned: workspaces, projects, tasks, tickets, jobs, members.

## 7. Known gaps and partial areas (verified)

* Tasks quick actions "Add Subtask", "Set Reminder", "Import Tasks" not implemented (no models); "Assign Task" = assignee field of Add Task. Calendar legend "Meeting / Deadline" has no meeting source.
* Approvals "Request Info" not implemented (no changes-requested state). Delegations and workflow rules are configuration only (see 6.3).
* Recurring "Custom" frequency cannot be created from the form; Yearly/Quarterly stored as MONTHLY 12/3.
* Mock "More" menu screens for All Workspaces (Shared, Roles, Modules, Groups, Reports, Audit), Recurring second-level screens (failed executions, exceptions) and Approvals second-level screens (escalations, SLA) are not built; only primary tabs exist.
* Export quick actions are not implemented.
* Task/recurring/approval creation requires an OFFICE workspace; an explanatory empty state is shown otherwise.
* No DB-backed tests; SQL builders were compiled against the PostgreSQL dialect only in a scratch script (not committed).
* Organization-wide list/summary endpoints are not restricted by workspace membership; only the workspace directory is.

## 8. Deviations from earlier specs

| Earlier spec | Says | Software does |
|---|---|---|
| `spec/05-office/core/07-tasks-todos.md` | Tasks are workspace Office records with tags, category, reminders, completion notes, link to clients/documents/events/tasks | `/tasks` is an organization-wide view over `office_tasks`; the task record is unchanged (links only to project, job, ticket; no tags, category, reminders, subtasks); status baseline TODO/IN_PROGRESS/BLOCKED/DONE/CANCELLED with derived OVERDUE |
| `spec/05-office/operations/02-recurring.md` | Recurring definitions are workspace Office records with their own frequency model | Engine is unchanged (DAILY/WEEKLY/MONTHLY + interval); QUARTERLY, HALF_YEARLY, YEARLY, CUSTOM are display buckets derived from MONTHLY intervals |
| `spec/05-office/operations/03-approvals.md` | Approval fields include `reference_number`, `target_record_type/id`, `approval_type`, `current_stage`, `due_at`; stage approvers by user/team/role; delegation allowed per decision rules; changes-requested effect; threshold/majority modes; target effects | Request type/priority/amount/due are in `work_approval_meta` (free-text type); no stored reference number; no target record link from this screen; approvers are users only; modes ANY/ALL; decisions APPROVED/REJECTED only; delegations and rules are not enforced; no target effects |
| `spec/00-foundation/06-workspace-model.md`, `spec/01-shell-navigation/02-navigation-model.md` | All Workspaces is a navigation entry listing workspaces | `/all-workspaces` is a directory with cards, counts, favourites, create, activity feed; shows only workspaces where the caller is member/owner; favourites persisted in `work_workspace_favorites` |
| Permission specs (`spec/05-office/core/09-office-core-permissions.md`, `spec/05-office/operations/10-operations-permissions.md`) | Per-feature candidate keys (e.g. `task.read`, approval-specific keys) | Reads use `office.task.read`, `office.recurring.read`, `office.approval.read`; new organization-level keys are `office.task_template.*`, `office.recurring_template.*`, `office.approval_delegation.*`, `office.approval_rule.*`, `office.work_setting.*`, `office.workspace_directory.*` |
