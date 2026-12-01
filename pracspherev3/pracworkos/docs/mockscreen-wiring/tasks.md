# Tasks / Todos wiring audit, round 2 (mocks 22.00 - 22.32)

Mocks: `mockscreens/22.00.00 Tasks _Overview.png` … `22.32.00 Tasks _Settings.png` (34 files; `22.22.00 Tasks_Tags & Categories.png` and `22.22.00 Tasks _Tags & Categories.png` are the same image, one screen).
Backend package: `backend/app/modules/tasks/` (the empty stub package, auto-registered through `router.py` `routers`). Frontend: `frontend/web/src/domains/work/tasks/` (+ small edits in `domains/work/tasks.tsx`).
Migration: `backend/migrations/versions/20261016_tasks_screens.py`, revision `tasks_0001`, down_revision `personal_banking_merge_0001`.

## Audit (before)

| Mock | Existing state (round 1, `work_screens`) |
|---|---|
| 22.00 Overview | Built (KPIs, My Tasks table, calendar, status donut, workspace bars, quick actions). Quick actions only navigated to Templates / Calendar / Recurring. |
| 22.01 My Tasks | Built as a plain table (no progress, reminder, upcoming reminders, calendar). |
| 22.02 All Tasks | Built as KPIs + plain table (no bulk bar, side panels, progress, reminder). |
| 22.03-22.06 By Workspace, By Priority, Calendar, Templates | Built; match the mocks closely. |
| 22.07-22.32 (26 screens) | Missing. No subtasks, checklists, dependencies, links, co-assignees, teams, tags, reminders, comments, attachments, time, activity, archive, kanban stage or task settings existed for office tasks. |

## Design decisions

* Tasks stay in `office_tasks`; engine fields (status, assignee, priority, project, due) are only written through `OfficeCoreService` (workspace RBAC `office.task.manage`, assignee membership check, assignment notifications). Everything else is a new organization-scoped table keyed by task id (OrganizationScreenMixin, RLS `tenant_isolation`, soft delete).
* `task_details` (1:1) carries progress, kanban stage (`IN_REVIEW` = engine `IN_PROGRESS` + stage), task type, category, team, estimate, escalation status, blocker type/reason/since, delegation, reopen counter, custom structure values and archive fields. Archiving is a flag (office tasks have no delete); every list except Archive hides archived tasks.
* One loader (`views.load_task_rows`) reads the organization's tasks with all extension data in ~12 set-based queries (capped at 5,000 tasks; **replaced 2026-10-16 by database-side filtering/paging/aggregation in `query.py`**, see Fixes); every task-list screen is a pure function over those rows (`filter_view`, `apply_filters`, `summarize`, `board`, `report`). This keeps 15 screens consistent and makes the rules unit-testable without a database.
* Child records use the shared CRUD factory with `before_create` hooks that check the task belongs to the caller's organization, copy its workspace, validate assignees/recipients/co-assignees as workspace members, block dependency cycles, and resolve link targets inside the organization.
* Activity / History: a `before_flush` listener records TASK_CREATED / STATUS_CHANGED / ASSIGNED / DUE_DATE_CHANGED / TASK_UPDATED for every `office_tasks` write in an authorized request (round 1's `/tasks/items`, office workspace pages, this package); rows are queued and added in `after_flush_postexec` so the task insert happens first. Writes outside an authorized request (no tenant context, e.g. workers) are skipped so the RLS check can never break the task write (**2026-10-16: worker writes with a tenant context are now logged with the system marker**, see Fixes). Comments, attachments, time, archive/restore and progress add their own activity rows.
* Every additional screen is a tab of `/tasks` (the mock tab bar shows the first 7 tabs + the current one; `OverflowTabs` folds the rest into "More"). Per-task data (subtasks, checklist, comments, time, activity) is also shown in a task detail drawer opened from any task title.
* Files: attachments upload through the existing Files & Documents flow (upload intent → bytes → finalize) into the task's workspace; `task_attachments` stores the document id + metadata. Link references store a URL.
* Recurring Tasks reads its own view (`/tasks/screens/recurring`, `target_type = TASK`, generated-task counts, next-28-day projection) and writes through round 1's `/recurring/items` endpoints (no change to `work_screens`).

## Screens

| Mock | Module key / route | Endpoints | Status |
|---|---|---|---|
| 22.00 Overview | `main` `/tasks` (round 1) | `/tasks/summary`, `/tasks/items`, `/tasks/calendar` | done (quick actions now open Subtasks / Reminders / Assignments / Recurring Tasks / List View import) |
| 22.01 My Tasks | `my-tasks` (round-2 screen replaces round-1 table) | `GET /tasks/screens/list?view=mine` | done |
| 22.02 All Tasks | `all-tasks` (round-2 screen replaces round-1 table) | `list?view=all`, `POST /tasks/actions/bulk` | done |
| 22.03 By Workspace / 22.04 By Priority / 22.05 Calendar / 22.06 Templates | round 1 modules | round 1 | done (unchanged) |
| 22.07 Assigned to Me | `assigned-to-me` | `list?view=assigned` | done |
| 22.08 Created by Me | `created-by-me` | `list?view=created` | done |
| 22.09 Team Tasks | `team-tasks` | `list?view=team`, CRUD `/tasks/teams` | done |
| 22.10 Unassigned Tasks | `unassigned` | `list?view=unassigned` | done |
| 22.11 Today | `today` | `list?view=today&tz_offset=` | done |
| 22.12 Upcoming | `upcoming` | `list?view=upcoming&range_days=` | done |
| 22.13 Overdue | `overdue` | `list?view=overdue`, `PATCH /tasks/actions/{id}/details` (escalation) | done |
| 22.14 Completed | `completed` | `list?view=completed`, `POST /tasks/actions/{id}/duplicate` | done |
| 22.15 Blocked | `blocked` | `list?view=blocked`, `POST /tasks/actions/{id}/status` (blocker type/reason) | done |
| 22.16 Recurring Tasks | `recurring-tasks` | `GET /tasks/screens/recurring`; round 1 `POST /recurring/items`, `/pause`, `/resume`, `/generate`, `/occurrences` | done |
| 22.17 Subtasks | `subtasks` | `GET /tasks/screens/subtasks`, CRUD `/tasks/subtasks` | done |
| 22.18 Checklists | `checklists` | `GET /tasks/screens/checklists`, CRUD `/tasks/checklist-items`, `POST /tasks/actions/checklist/{id}/move` | done |
| 22.19 Dependencies | `dependencies` | `GET /tasks/screens/dependencies` (status, map, cycles), CRUD `/tasks/dependencies` | done |
| 22.20 Linked Work | `linked-work` | `GET /tasks/screens/links`, `GET /tasks/screens/link-targets`, CRUD `/tasks/links` | done |
| 22.21 Assignments | `assignments` | `GET /tasks/screens/assignments`, `POST /tasks/actions/{id}/assign`, CRUD `/tasks/collaborators`, `/tasks/teams` | done |
| 22.22 Tags & Categories (both files) | `tags-categories` | `GET /tasks/screens/taxonomy`, CRUD `/tasks/terms`, `/tasks/custom-fields`, `PUT /tasks/actions/{id}/terms` | done |
| 22.23 Reminders | `reminders` | `GET /tasks/screens/reminders`, CRUD `/tasks/reminders` (snooze / escalate / done via PATCH) | partial (no delivery scheduler, see gaps) |
| 22.24 Notes & Comments | `comments` | `GET /tasks/screens/comments`, CRUD `/tasks/comments`, `POST /tasks/actions/comments/{id}/like`, CRUD `/tasks/collaborators` | done |
| 22.25 Attachments | `attachments` | `GET /tasks/screens/attachments`, CRUD `/tasks/attachments`, Files & Documents upload/download | done |
| 22.26 Time Tracking | `time-tracking` | `GET /tasks/screens/time`, `/time/entries`, CRUD `/tasks/time-entries`, `POST /tasks/actions/{id}/timer/start|stop` | done |
| 22.27 Activity / History | `activity` | `GET /tasks/screens/activity` | done |
| 22.28 Board / Kanban | `board` | `GET /tasks/screens/board`, `POST /tasks/actions/{id}/move` (drag & drop) | done |
| 22.29 List View | `list-view` | `list?view=all`, `bulk`, `POST /tasks/actions/import` | done |
| 22.30 Reports | `reports` | `GET /tasks/screens/reports` | done (schedule report / save view not built) |
| 22.31 Archive | `archive` | `list?view=archive`, `POST /tasks/actions/{id}/archive|restore`, bulk restore | done |
| 22.32 Settings | `settings` | `GET|PUT /tasks/config`, `GET /tasks/config/permissions`, CRUD `/tasks/terms` (categories), `/tasks/notification-rules`, round 1 `/tasks/templates` | done |

Task row actions (every list): view details, edit, start, send to review, complete / reopen, block (type + reason) / unblock, progress, reassign, delegate, reminder, subtask, tags & category, move to project, estimate, escalate, duplicate, cancel, archive / restore. Bulk: assign, status, priority, add tag, escalate, archive (restore on Archive), CSV export.

## Endpoints added (all under `/api/v1`, organization scope)

* Screens: `GET /tasks/screens/list|board|reports|subtasks|checklists|dependencies|links|link-targets|assignments|taxonomy|reminders|comments|attachments|time|time/entries|activity|recurring`.
* Actions: `PATCH /tasks/actions/{task_id}/details`, `PUT .../{task_id}/terms`, `POST .../{task_id}/status|move|assign|archive|restore|duplicate|timer/start|timer/stop`, `POST /tasks/actions/bulk|import`, `POST /tasks/actions/checklist/{item_id}/move`, `POST /tasks/actions/comments/{comment_id}/like`.
* CRUD (list / create / stats / get / patch / delete / restore): `/tasks/subtasks`, `/tasks/checklist-items`, `/tasks/dependencies`, `/tasks/links`, `/tasks/collaborators`, `/tasks/teams`, `/tasks/reminders`, `/tasks/comments`, `/tasks/attachments`, `/tasks/time-entries`, `/tasks/terms`, `/tasks/custom-fields`, `/tasks/notification-rules`.
* Settings: `GET|PUT /tasks/config`, `GET /tasks/config/permissions`.
* No route sits directly under `/tasks/{param}`; the test suite asserts there is no (method, path) collision with round 1's `work_screens` routes.

Permissions (registered in the migration, round-1 pattern `office.<resource>.<action>`): `office.task_detail|task_subtask|task_checklist|task_dependency|task_link|task_assignment|task_reminder|task_comment|task_attachment|task_time_entry|task_taxonomy|task_config.{read,create,update,delete,manage}`. Admin roles get all; member roles get read on all and manage on the day-to-day resources (detail, subtask, checklist, dependency, link, reminder, comment, attachment, time entry). Screen reads use the existing `office.task.read` (`office.recurring.read` for Recurring Tasks). Engine writes still require workspace `office.task.manage`.

## Tables (migration `tasks_0001`)

`task_teams`, `task_terms` (CATEGORY / TAG / LABEL), `task_details` (1:1 `office_tasks`), `task_term_links`, `task_custom_fields`, `task_subtasks`, `task_checklist_items`, `task_dependencies` (unique pair, no self link), `task_links`, `task_collaborators`, `task_assignment_events`, `task_reminders`, `task_comments`, `task_attachments`, `task_time_entries`, `task_activity`, `task_notification_rules`, `task_config` (unique per org). All created with `screen_table(scope="organization")`: GUC-default organization_id, composite workspace FK, indexes, RLS + `tenant_isolation` policy, soft delete.

## Fixes (2026-10-16)

Migration `backend/migrations/versions/20261016_tasks_fixes.py`, revision `tasks_fix_0001`, down_revision `work_automation_0001`.
Background work: `backend/app/modules/tasks/automation.py` (auto-discovered by the work-automation runner).

| # | Gap | Fix |
|---|---|---|
| 22.23 | Reminders never sent | Periodic handler `tasks.reminders` (60 s): sends due reminders at `remind_at - notify_before_minutes` through `deliver()` on the reminder's channels (new `task_reminders.channels`; default = Settings › Reminder Defaults in-app/email switches), the Settings "Additional Reminder" heads-up, snooze expiry (re-send, back to SCHEDULED) and escalation (`escalate_after_minutes` after the due date: reminder ESCALATED, task `escalation_status` ESCALATED, recipient + creator + team lead notified). Watermarks `sent_at` / `additional_sent_at` / `escalated_at` + dedupe keys make it idempotent; `last_outcome` records the real result (in-app written / channel queued / opted out). Closed or archived tasks: reminder marked DONE, nothing sent. "Enable task reminders" off = nothing sent. Snooze goes through `POST /tasks/actions/reminders/{id}/snooze` (honours "Enable snooze" + default duration). Reminders screen shows channels, sent time/outcome, SENT status and the channel configuration. |
| 22.23 | Notification rules stored only | Periodic handler `tasks.notification_rules` (60 s): TASK_ASSIGNED / STATUS_CHANGED / COMMENT_ADDED fire from the activity log (`task_activity.notified_at` marker, 24 h window), DUE_REMINDER fires once per due date inside the Default Reminder window (`task_details.due_soon_notified_for`), TASK_OVERDUE once per due date (`overdue_notified_for`, due within the last 30 days). Recipients: assignee (assignment), assignee + creator + collaborators minus the actor (status/comment), assignee or creator (due soon), assignee + creator (overdue). TASK_ASSIGNED skips IN_APP (the office engine already writes "You were assigned"). Channels now include SMS / WhatsApp; Settings shows which channels are configured (`GET /tasks/config/channels`). |
| 22.30 | Schedule Report / Save View | `task_report_schedules` (+ CRUD under `/tasks/report-schedules`, `POST .../{id}/run`) and periodic handler `tasks.report_schedules` (300 s) delivering the period summary + deep link (`/tasks/reports?from=..&to=..&workspace=..`) via `deliver()` on DAILY / WEEKLY / MONTHLY cadence (local hour via stored tz offset). Recipients must be org members with task read. Save View = `task_saved_views` (screen REPORTS, period kept relative). Reports page: Views menu, Schedule Report modal, Scheduled Reports panel (send now / pause / delete). |
| List View | Save Filter | Saved Filters menu on List View, All Tasks and My Tasks (`/tasks/saved-views`, private per user, overwrite by name, optional default applied on open). |
| Overview / Today | Add Meeting | `POST /tasks/actions/{id}/meeting` creates a real `office_meetings` row (the global Calendar reads it) through `OfficeAdvancedService.create_meeting` (`office.meeting.manage`, attendees must be workspace members) with `record_type=office.task`, plus a MEETING_SCHEDULED activity; the detail drawer lists the task's meetings (`GET /tasks/screens/meetings`). Quick action on Overview and Today, row menu everywhere. |
| Unassigned | Move to Workspace | `POST /tasks/actions/{id}/move-workspace`: same organization, Office type, active; `office.task.manage` in source AND target; assignee must be a target member (or `unassign_if_not_member`); project/job/ticket links cleared; reference re-issued on collision; all child rows (details, tags, subtasks, checklist, links, collaborators, assignment history, reminders, comments, attachments, time, activity, dependencies as successor) move; non-member subtask assignees / reminder recipients cleared and collaborators removed; MOVED_WORKSPACE activity lists what changed. Attachments keep `document_workspace_id` (their Files & Documents workspace) so downloads keep working. |
| Overdue | Create Follow-up | `POST /tasks/actions/{id}/follow-up` creates the task through `OfficeCoreService` (same workspace, defaults: "Follow-up: …", due tomorrow, same assignee/priority), task type FOLLOW_UP, `task_links` row (target TASK, relationship FOLLOW_UP) and FOLLOW_UP_CREATED activity on both tasks. Linked Work supports the TASK target. |
| Templates | Usage count | `task_details.template_id`; the New Task drawer "Use" flow calls `POST /tasks/actions/{id}/apply-template` (records usage, applies the estimate, turns the template checklist into checklist items once). Settings › Templates shows "Tasks created" (`GET /tasks/screens/template-usage`). |
| Round 1 | Archived tasks visible | `work_screens` `_task_conditions` (Overview table, By Workspace, By Priority, `/tasks/items`, calendar) and `/tasks/summary` exclude tasks with `task_details.archived_at`. |
| Custom fields | No per-task editor | "Custom fields" tab in the task detail drawer; `PUT /tasks/actions/{id}/custom-values` validates by type (dropdown option, number, ISO date, text ≤ 500) and `task_custom_fields.required` (new switch on the structure form). `DetailPatch.custom_values` uses the same validation. |
| Statuses | Relabel only | Settings › Statuses can add custom statuses mapped onto a base engine status (like jobs `stage`). Status action / board move accept custom keys; the task keeps `custom_status` + `custom_status_base` (ignored automatically when the engine status later changes elsewhere). Lists show the configured label/colour (engine statuses too), the status filter offers custom statuses, the board shows one column per custom status after its base column, the row menu has "Set status: …". Removing a custom status in use is refused (409). |
| Permissions | Read-only | Settings › Permissions edits a role's task access level (`PUT /tasks/config/permissions/{role_id}`) and creates task roles (`POST /tasks/config/permissions/roles`) through `roles` / `role_permissions` with the RBAC guard rails (`organization.role.manage`, system roles immutable, editor must hold each granted key, grants at the role's max scope condition). No Settings role editor existed in `settings_screens` to deep-link to. |
| Scale | 5,000-task in-memory cap | `app/modules/tasks/query.py`: list views, board, reports, assignments, tags & categories, time tracking and activity filter / sort / paginate / aggregate in PostgreSQL (`COUNT(*) FILTER`, `GROUP BY`, cumulative daily counts for report trends); only the page rows (and top-6 panel rows) are enriched. Exports cap at 500 rows per export and say so when the total is larger. |
| Move | Attachments after a move | Each attached document is copied into the target workspace with the new additive `DocumentService.copy_to_workspace` (files_documents): new document + version 1 (source COPY) written from the checksum-verified stored bytes to a new storage object, `documents.download` on the source + `documents.create` (+ sensitive read) in the target, audit event `documents.document.copied`; the attachment is repointed and the original document stays untouched. Missing document rights in the target fail the move (403 TASK_ATTACHMENT_COPY_FORBIDDEN); a document whose bytes are unavailable keeps pointing at the old workspace (noted in the activity). |
| Custom fields | Required fields on create | Enforced (422 TASK_CUSTOM_FIELD_REQUIRED naming the fields) on round-1 `POST /tasks/items` (new optional `custom_values`, also accepted by `PATCH /tasks/items`), CSV import (extra columns named like the structure), follow-up (copies the original's values), duplicate and template apply. The New Task drawer shows the active custom structures, required ones first and mandatory. |
| Activity | Worker changes skipped | Task writes without a principal (automation runner, recurring generator) are logged with `task_activity.is_system = true`, actor NULL ("System"), audit owner = task creator; the handlers add REMINDER_SENT / ESCALATED system rows. Only code with no tenant context at all is still skipped (an insert would fail RLS). |

Also applied: Settings default priority / default status are used by the New Task drawer and CSV import; status and priority labels from Settings show in the list screens and exports.

## Known gaps / owner decisions

* Meetings created from a task stay in the task's workspace at creation time when the task later moves.
* Required custom fields are not enforced on task writes outside the Tasks screens' reach (office workspace pages, recurring generator, status-only PATCH /tasks/items without `custom_values`).
* "Ageing" on Unassigned = days since creation; Overdue ageing = days overdue; Blocked ageing = days blocked (from `blocked_since`, falling back to the task's last update when a task was blocked outside the new status action).
* Activity before 2026-10-16 is not backfilled; rows written before `tasks_fix_0001` are marked notified so no historic rule notifications are sent.
* Child-record screens (subtasks, checklists, dependencies, links, reminders, comments, attachments, recurring) still aggregate their own rows in memory; they never had a cap, nothing drops out.

## Integrator requests

* `alembic merge` heads (adds head `tasks_0001`), then `alembic upgrade head`.
* 2026-10-16 fixes: migration `tasks_fix_0001` (down_revision `work_automation_0001`); run the automation runner (`python scripts/work_automation_worker.py --loop` or `PRACWORKOS_AUTOMATION_INPROCESS=true`) so reminders, notification rules and scheduled reports are delivered; SMTP_* / TWILIO_* settings enable the external channels.
* Shared-file edits (additive): `frontend/web/src/domains/work/index.ts` (tasks block + `import * as TaskScreens from "./tasks/screens"`; round-1 `MyTasksPage`/`AllTasksPage` registrations replaced by the round-2 screens), `frontend/web/src/domains/work/tasks.tsx` (exported `TaskDrawer`, `TaskDefaults`, `CalendarPanel`; Overview quick actions retargeted).

## Tests

`backend/tests/test_tasks_screens.py` (22 tests): route table + no collision with round 1, permission keys, migration metadata vs mapped tables, 422 validation, list route with stubbed authorize/loader, display status / board column, row derivation, every list view rule, filters + sorting + paging, summary breakdowns, buckets, board + report, dependency cycles + status, reminder / attachment / assignment helpers, recurring projection (month-end anchoring), child-row normalization, task activity events from attribute history, status side effects, config merge + RBAC levels, config duplicate rejection, schema validation, and every loader / screen query compiled with the PostgreSQL dialect on a recording session. No DB-backed tests (no disposable PostgreSQL).

2026-10-16 fixes: the file now has 49 tests (fake-session style) - new migration metadata, handler registration, every new SQL read model compiled and executed on a recording session with a GROUP-BY-bind check, archived exclusion in round 1, custom statuses, custom field validation, role levels / RBAC guard rails, saved views + schedule schemas, next-run computation, reminder/escalation/notification-rule/report handlers (deliver() rows, watermarks, system activity), the worker activity marker, move-workspace, follow-up, template usage, snooze and reminder defaults. The same paths were also executed against a throwaway PostgreSQL database (create_all of the involved tables, dropped afterwards).

## Visual fidelity pass (2026-10-22)

The Tasks / Todos (22.xx) page bodies were compared with the mock PNGs and restyled.

- KPI tiles use the shared Jobs fidelity kit (`domains/jobs/fx.tsx`). Quick Actions use `TkQuickActions` in `tasks/ui.tsx`, which has lucide icons.
- Every task list (Overview, My Tasks, All Tasks and the TaskListScreen views) now has:
  - a page gutter and dense tables;
  - a workspace-coloured icon on the title;
  - a workspace badge cell;
  - light rounded priority and status pills;
  - a search icon and an icon on the Add Task button.
- The Overview calendar has a legend, and its agenda list is height-capped. A text-only banner was added under Quick Actions.
- By Workspace (22.03) is a new card view (`tasks/ByWorkspaceCards.tsx`). Each workspace gets a card with its task count, completion bar, Open / In Progress / Completed / Overdue counts and its next three tasks. The page also has a workspace share donut, upcoming deadlines, quick actions and a Card View / Table View toggle. All the data comes from `GET /tasks/screens/list`: one overall call plus one call per workspace.

### Visual fidelity pass, second round (2026-10-22)

- By Priority (22.04): this page was rebuilt as stacked priority groups (Urgent, High, Medium, Low). Each group has a tinted header and five rows, with "Show more" to load more. The page also has a 6-tile KPI row, a priority donut, upcoming deadlines, Quick Actions and the banner.
- Calendar View (22.05): new page with a KPI row, a month grid with priority-coloured chips and "+N more", a workspace filter, Today's Agenda, Upcoming Deadlines, a Schedule Summary donut and Quick Actions. The data comes from `GET /tasks/calendar`. The mock's meetings and reminders are not part of that data, so the page shows tasks only.
- Templates (22.06): moved off the generic ResourcePage onto a mock-style table with icon tiles, step counts, a priority pill, a row menu, a priority donut, an Active Templates list and Quick Actions. Create, edit, archive and use work as before.
- Board (22.28): tinted column headers with icons, priority dots on the cards, lucide icons for the checklist and comment counts (the emoji are gone), and an icon Board / List / Table switch.
- Reports (22.30): KPI icons, vertical bars for Overdue Trends and Task Ageing, icons in Report Summary, insight icons and completion-rate bars for Top Performers.
- Every "+ " text button in the Tasks screens now uses the Plus icon, and the leftover glyphs (the comment kebab, the timer dots) are lucide icons. KPI labels such as comments, mentions, notes, attachments, participants, subtasks, rate and workspace now get matching icons through `iconForLabel` in `jobs/fx.tsx`.
- The other list and record screens (22.07 to 22.27, 22.29, 22.31, 22.32) already followed the mock layout from round 2. Several of them (subtasks, comments, attachments and others) are empty in the demo data, so they were not checked with rows.
