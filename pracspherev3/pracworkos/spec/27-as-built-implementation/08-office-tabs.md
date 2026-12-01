# Office Workspace Tabs As Built

Status: As-built (SPEC-033, 2026-10-08)

## Purpose and Source of Truth

This file documents the Office workspace (workspace type `OFFICE`) tab set as implemented on 2026-10-08, including the 10 work tabs (09.00-09.10) and the 10 library/advanced tabs (09.11-09.21) added by the mock-screen wiring. Facts are derived from code; where `docs/mockscreen-wiring/office.md` disagrees with code, the code wins (see Known Gaps).

| Concern | Code |
|---|---|
| Tab registration (keys, labels, `override`, `order`) | `frontend/web/src/domains/office/index.ts` |
| Legacy tab list and merge rules | `frontend/web/src/workspaces/navigation.ts` (`OFFICE_MODULES`, `getWorkspaceModules`), `frontend/web/src/workspaces/WorkspacePage.tsx` |
| Pages | `frontend/web/src/domains/office/*Page.tsx`, `workCommon.tsx`, `ListDetailScreen.tsx`, `common.tsx`, `OfficeFormDrawer.tsx` (drawer used instead of the kit `FormDrawer`) |
| Library/advanced models, CRUD configs, actions, insights | `backend/app/modules/office_screens/{models,router,schemas,service,instantiate,constants}.py` |
| Work-tab read views (09.00-09.10) | `backend/app/modules/office_screens/{work_router,work_service}.py` |
| Migration | `backend/migrations/versions/20261008_office_screens.py` (`office_0001`, 10 tables) |
| Legacy/core tables still used by the work tabs | `office_core`, `office_operations`, `office_advanced`, `office_library` modules |
| Tests | `backend/tests/test_office_screens.py`, `backend/tests/test_office_work_screens.py` |

`office_screens/router.py` exports `routers = [custom, work_router, *CRUD routers]`; all are auto-registered by `app/api/domain_routers.py`.

## Scope Model (organization vs workspace)

Workspace scoped. Every route is `/api/v1/office/workspaces/{workspace_id}/...` and every request is authorized with `workspace_types=("OFFICE",)`; a non-OFFICE workspace is rejected. All 10 new tables use `WorkspaceScreenMixin` (`workspace_id NOT NULL`, `organization_id` GUC default, RLS, soft delete, `version`, audit columns). The 09.00-09.10 tabs read the existing workspace-scoped core tables (`office_clients`, `office_projects`, `office_service_tickets`, `office_jobs`, `office_tasks`, `office_recurring_*`, `office_approval_*`) and write through the existing `office_core` / `office_operations` endpoints.

The organization-wide top-level sections (Projects, Service, Jobs, Tasks, Recurring, Approvals, Service Catalog, Job Cards) are separate screens over the same core tables; they are documented in other files of this folder. The Office `service-catalog` and `job-cards` tabs documented here use different tables (`office_catalog_services`, `office_job_card_defs`) from those sections.

## Screens and Routes

URL shape: `/workspaces/<workspaceId>/<tabKey>/<recordId?>`. A `recordId` segment preselects a record in the detail panel on the library/advanced tabs. Tab strip is `OverflowTabs` (single row, overflow collapses into a "More" menu; the active tab stays visible).

### Tab strip order

Legacy tabs keep order 0,10,...,110; registered extras use `order` 200-290. A registration with `override: true` replaces the legacy page, and its label replaces the legacy label.

| Order | Key | Label shown | Page | Source |
|---|---|---|---|---|
| 0 | overview | Overview | OverviewPage | override of legacy |
| 10 | clients | Clients | ClientsPage | override |
| 20 | projects | Projects | ProjectsPage | override |
| 30 | service-tickets | Service Tickets | TicketsPage | override |
| 40 | jobs | Jobs | JobsPage | override |
| 50 | tasks | Tasks / Todos | TasksPage | override (legacy label was "Tasks") |
| 60 | recurring | Recurring | RecurringPage | override |
| 70 | approvals | Approvals | ApprovalsPage | override |
| 80 | team-workload | Team & Workload | TeamPage | override |
| 90 | calendar-sla | Calendar | CalendarPage | override (legacy label was "Calendar & SLA") |
| 100 | reports | Reports | legacy `OfficeAdvancedPage` (not overridden) | legacy |
| 110 | library | Library | placeholder, see below | legacy key, no page |
| 200 | service-catalog | Service Catalog | CatalogPage | override |
| 210 | ticket-templates | Ticket Templates | TemplatesPage | override |
| 220 | job-cards | Job Cards | JobCardsPage | override |
| 230 | documents | Documents | DocumentsPage | override |
| 240 | timesheets | Timesheets / Time Tracking | TimesheetsPage | override |
| 250 | meetings | Meetings & Notes | MeetingsPage | override |
| 260 | communications | Communications | CommunicationsPage | override |
| 270 | automation | Automation | AutomationPage | override |
| 280 | activity-log | Activity Log | ActivityLogPage | new key |
| 290 | settings | Settings | SettingsPage | override |

Legacy leftovers that are still reachable: the `reports` tab renders the legacy `OfficeAdvancedPage` reports view (quick time-entry form and summary; not the `reports_screens` section). The `library` tab key has no handler (`OFFICE_LIBRARY_MODULE_KEYS` contains `service-catalog, ticket-templates, job-cards, documents` only), so it renders the generic "awaiting its implementation batch" placeholder. The legacy `activity` key of `OfficeAdvancedPage` has no tab (the new tab key is `activity-log`).

### 09.00-09.10 Work tabs (read views `/work/*`, writes to core endpoints)

All lists are server-paged (`limit` default 10, max 200), support `q`, `tab`, `sort`, and return `{items,total,limit,offset}`. Unknown `tab` values return 422 `INVALID_TAB`. Writes: clients `/clients`, projects `/projects`, tickets `/service-tickets`, jobs `/jobs`, tasks `/tasks`, recurring `/operations/recurring`, approvals `/operations/approvals` (under the workspace prefix).

| Tab | What it shows | List tab filters (server) |
|---|---|---|
| Overview | KPI row: open work (projects+tickets+jobs+tasks), overdue, upcoming deadlines (30 days), team utilisation, active/total clients; Open Work panel with All/Projects/Tickets/Jobs/Tasks tabs (8 per kind); upcoming deadlines (top 5 of tickets, jobs, tasks); team workload (top 6); recent activity (8); next recurring (4); quick-create drawers for ticket, project, job, client, task | n/a |
| Clients | List and detail with linked work (`/work/clients/{id}/linked`) | active, inactive, archived |
| Projects | List, detail, linked work; overdue flag by `end_date` | active, planned, on_hold, completed |
| Service Tickets | List, detail, linked work | open (NEW, TRIAGED), in_progress, on_hold (WAITING), resolved, closed (CLOSED, CANCELLED) |
| Jobs | List, detail, linked work | open (PLANNED, READY), in_progress, waiting (BLOCKED), completed |
| Tasks / Todos | List, detail, linked work | completed (DONE), in_progress, not_started (TODO) |
| Recurring | List with computed cycle label, `display_status` (MISSED if active and `next_run_at` in the past, UPCOMING within 7 days), generated count, last run, occurrence history | monthly (interval 1), quarterly (interval 3), yearly (interval 12), active, paused |
| Approvals | List with stage stepper and approver decisions; Approve / Reject with comment for the current-stage approver (`POST /operations/approvals/{id}/decision`); create with 1-2 stages and an optional related record | mine (pending and I am an undecided approver of the current stage), pending, approved, rejected, cancelled |
| Team & Workload | Active workspace members with open items by type (projects, jobs, tickets, tasks, approvals), overdue, completed this month, workload percent, availability | available, busy, overloaded |
| Calendar | Day / Week / Month views with prev/next/today; window API max 62 days; events: MEETING (from `office_meeting_records`), JOB, TASK, TICKET (due dates) and RECURRING (next run); filters event type and assignee; event detail with Mark Done / Run Now / open record; upcoming events and event breakdown insights; New Event drawer posts to `/meeting-records`. Events are listed per day (no time-grid layout) | n/a |

Computed rules for the work tabs (from `work_service.py`): `my` / `team` tabs on core kinds compare the assignee/owner column to the caller; workload percent = open items * 100 / 15 (`CAPACITY_ITEMS`); availability = OVERLOADED above 100, BUSY from 80 (`BUSY_THRESHOLD`), else AVAILABLE; `overdue` = due before now and status in the open set (projects compare `end_date` to today).

### 09.11-09.21 Library and advanced tabs

Each page is a KPI row, filters, a server-paged table, a detail panel (deep-linkable), create/edit drawers and an insights column. Insights come from `GET insights/<name>`.

| Tab | Detail panel | Actions beyond CRUD | Insight cards (response keys) |
|---|---|---|---|
| Service Catalog | required documents, owner, Edit | Create Ticket (`POST catalog-services/{id}/request`) | total, active, active_categories, standard_slas, workflow_templates, required_document_sets, popular_services, by_category, sla_overview |
| Ticket Templates | Details / Jobs-Checklist / Assignment | Use This Template (`POST ticket-template-defs/{id}/use`) | total, service_categories, avg_sla_days, predefined_jobs, auto_assignment, by_category, sla_distribution, top_used, auto_assign_split |
| Job Cards | Details / Steps / Documents / Dependencies | Use This Job Card (`POST job-card-defs/{id}/use`) | total, active, avg_duration_days, total_steps, required_documents, with_dependencies, by_category, duration_distribution, common_dependencies, top_used |
| Documents | Details / Version History | New Version (`POST document-records/{id}/versions`); "Upload Document" creates a metadata row | total, client_documents, working_papers, templates, generated_files, storage_used/quota/percent, by_category, by_type, storage_by_category, recent_uploads |
| Timesheets | entry detail | Submit, Approve, Reject (with note), Edit | per-user and team hours, total/billable/non-billable hours, billable and utilisation percent, missing timesheets, pending approval, by_work_type, weekly_trend |
| Meetings & Notes | Details / Agenda / Minutes / Action Items (inline status) / Linked Work | Join Meeting (opens `meeting_url`) | total, client, internal, open_action_items, decisions, by_type, trend, action_status, upcoming |
| Communications | history timeline, attachments (names) | Reply, Log Call, Add Note (`POST communication-records/{id}/entries`), Mark Follow-up Done | total, client_emails, internal_messages, calls_logged, pending_follow_ups, response_due_today, by_channel, by_audience, follow_up_trend, upcoming_follow_ups |
| Automation | Details / Conditions / Execution Log / Notifications | Run Now, Pause, Activate, Mark success / Mark failed on queued runs | total, active_rules, triggered_today, sla_actions, escalations, notifications_sent, by_category, execution_trend, upcoming_actions |
| Activity Log | before/after status, metadata; read-only | none | total, user_actions, status_changes, comments, files_uploaded, system_events, by_category, trend, most_active_users |
| Settings | Details / Rules / History / Linked Modules | configured-items editor (one item per line `Label | description | #color`) | total, office_defaults, configured_items, workflow_rules, access_settings, module_settings, notification_settings, by_module, notification_channels, roles, recent |

Activity Log shows category tabs (All Activity, Created, Updated, Assigned, Completed, Comments, Uploads, System) with counts, user and module filters and a date window. The STATUS_CHANGED and OTHER categories exist in the API but have no tab.

## Entities

All tables carry the mixin columns (`id`, `workspace_id`, `organization_id`, `created_at`, `updated_at`, `version`, `deleted_at/by`, `created_by_user_id`, `updated_by_user_id`). `status`-like columns are `String(32)` validated by schema `Literal` types (no DB check constraints). JSON lists are `JSONB NOT NULL default []`.

| Table | Key columns (beyond mixin) | Enums | Constraints and indexes |
|---|---|---|---|
| `office_catalog_services` | code, name, category, description, sla_days, workflow_name, workflow_steps, pricing_type, price numeric(12,2), pricing_note, owner_user_id, required_documents, checklist_items, ticket_template_ids, request_count, status | status ACTIVE/INACTIVE/DRAFT; pricing_type FIXED/MONTHLY/HOURLY/ON_REQUEST | unique (workspace_id, code); index (workspace_id, status); sla_days 0-3650 |
| `office_ticket_template_defs` | code, name, description, service_type, category, service_name, department, default_priority, sla_days, auto_assign, default_assignee_user_id, predefined_jobs, checklist_items, required_documents, usage_count, status | priority LOW/MEDIUM/HIGH/URGENT; auto_assign ASSIGNED/UNASSIGNED/CONDITIONAL | unique (workspace_id, code); index (workspace_id, status) |
| `office_job_card_defs` | code, name, description, service_name, category, department, responsible_role, expected_duration_days, default_priority, steps, required_documents, dependencies, usage_count, status | as above | unique (workspace_id, code); index (workspace_id, status) |
| `office_document_records` | name, description, client_id (FK office_clients SET NULL), client_name, project_name, category, doc_type, origin, access_level, size_bytes, version_label, versions, tags, required_documents, location_path, file_id (no FK) | category CHECKLIST/WORKING_PAPER/CLIENT_DOCUMENT/TEMPLATE/GENERATED/OTHER; doc_type PDF/EXCEL/WORD/IMAGE/OTHER; origin CLIENT/INTERNAL/TEMPLATE/GENERATED; access_level INTERNAL/CLIENT_TEAM/CLIENT_VISIBLE | index (workspace_id, category), index (client_id) |
| `office_timesheet_entries` | entry_no, work_date, user_id (FK users RESTRICT), title, description, work_type, billing_type, hours numeric(6,2), client_id, client_name, project_name, linked_record_type/id, checklist, status, approver_user_id, approved_at, review_note | work_type PROJECT/TICKET/JOB/MEETING/ADMIN/OTHER; billing BILLABLE/NON_BILLABLE; status DRAFT/SUBMITTED/APPROVED/REJECTED | unique (workspace_id, entry_no); index (workspace_id, work_date); index (user_id, status); hours > 0 and <= 24 |
| `office_meeting_records` | title, meeting_type, description, client_id, client_name, project_name, starts_at, ends_at, location, meeting_url, organizer_user_id, participants, agenda, minutes, decisions, action_items, linked_work, status | type CLIENT/INTERNAL/PROJECT/SERVICE_TICKET; status SCHEDULED/IN_PROGRESS/COMPLETED/CANCELLED; action item NOT_STARTED/IN_PROGRESS/COMPLETED/OVERDUE | indexes (workspace_id, starts_at), (workspace_id, status); ends_at after starts_at (schema validator) |
| `office_communication_records` | ref_no, channel, audience, subject, body, contact_name, contact_email, client_id, client_name, linked_work_ref/label/type, owner_user_id, occurred_at, follow_up_date, participants, tags, attachments (names), history, status | channel EMAIL/WHATSAPP/CALL/MESSAGE/NOTE/LETTER/INTERNAL; audience CLIENT/INTERNAL; status OPEN/PENDING/COMPLETED/CLOSED; entry kind EMAIL_IN/EMAIL_OUT/CALL/NOTE/MESSAGE/LETTER | unique (workspace_id, ref_no); indexes (workspace_id, occurred_at), (workspace_id, status) |
| `office_automation_rules` | code, name, description, category, module_scope, trigger_label, condition_text, action_label, frequency, steps, notification_channels, linked_workflow, owner_user_id, status, next_run_at, last_run_at, run_count, success_count, failure_count | category ASSIGNMENT/STATUS_UPDATE/REMINDER/ESCALATION/SLA_ACTION/RECURRING/NOTIFICATION; status ACTIVE/PAUSED/DRAFT/ERROR | unique (workspace_id, code); index (workspace_id, status) |
| `office_automation_rule_runs` | rule_id (FK rule CASCADE), status, message, trigger_source (default MANUAL), started_at | status QUEUED/SUCCESS/FAILED | index (rule_id, created_at) |
| `office_setting_defs` | code, name, module, description, owner_user_id, effective_scope, value (JSONB object), items, rules, notification_channels, linked_modules, status | module GENERAL/SERVICE_TICKETS/ACCESS_CONTROL/JOBS/PROJECTS/NOTIFICATIONS/WORKFLOW/GLOBAL/OTHER; status ACTIVE/DRAFT/INACTIVE | unique (workspace_id, code); index (workspace_id, module) |

The Activity Log has no table of its own: it reads `office_activity_events` (module `office_advanced`) and derives the category from `event_type` text (first match wins): status -> STATUS_CHANGED, assign -> ASSIGNED, comment -> COMMENTS, upload/file/attach -> UPLOADS, complet/approved/resolved/closed/done -> COMPLETED, creat/logged -> CREATED, updat/edit/chang -> UPDATED, system/automation/scheduler/run -> SYSTEM, else OTHER.

## API Endpoints

Prefix `/api/v1/office/workspaces/{workspace_id}`. Read = `office.<resource>.read`, writes = `office.<resource>.manage`.

### CRUD kit resources

Each gives `GET /<path>` (`q`, `sort`, `limit`, `offset`, `include_deleted`, filter fields, `linked_workspace_id`), `POST`, `GET /stats`, `GET /{id}`, `PATCH /{id}` (body `version`; mismatch -> 409 `VERSION_CONFLICT`), `DELETE /{id}` (soft, 204), `POST /{id}/restore`.

| Path | Permission resource | Filter fields | Search fields |
|---|---|---|---|
| `catalog-services` | `office.catalog` | status, category, pricing_type, owner_user_id | name, code, description, category |
| `ticket-template-defs` | `office.ticket_template` | status, category, service_type, default_priority, department, auto_assign | name, code, description, service_name |
| `job-card-defs` | `office.job_card` | status, category, department, responsible_role, service_name, default_priority | name, code, description, service_name, responsible_role |
| `document-records` | `office.document_library` | category, doc_type, origin, access_level (stats by category) | name, client_name, project_name, description |
| `timesheet-entries` | `office.timesheet` | status, work_type, billing_type, user_id, client_id | entry_no, title, client_name, project_name, description |
| `meeting-records` | `office.meeting` | status, meeting_type, organizer_user_id, client_id | title, client_name, project_name, agenda, minutes |
| `communication-records` | `office.communication` | status, channel, audience, owner_user_id | ref_no, subject, contact_name, client_name, linked_work_ref, body |
| `automation-rules` | `office.automation` | status, category, module_scope, owner_user_id | name, code, description, module_scope, trigger_label, action_label |
| `setting-defs` | `office.settings` | status, module, owner_user_id (stats by module) | name, code, description |

### Custom endpoints

| Method and path | Behaviour | Permission |
|---|---|---|
| `GET {timesheet-entries,meeting-records,communication-records,document-records}/search` | CRUD list plus `date_from`/`date_to` (on work_date, starts_at, occurred_at, updated_at); `date_to` before `date_from` -> 422 | resource read |
| `GET insights/{catalog,ticket-templates,job-cards,documents,timesheets,meetings,communications,automation,settings,activity}` | aggregates; timesheets, meetings, activity accept `date_from`/`date_to` | `office.catalog/ticket_template/job_card/document_library/timesheet/meeting/communication/automation/settings/activity .read` |
| `GET activity-events`, `GET activity-events/{id}` | read-only view of `office_activity_events`; filters category, actor_user_id, record_type, q, date window | `office.activity.read` |
| `POST catalog-services/{id}/request` | creates a ticket (priority MEDIUM, SLA days, default assignee = service owner), `request_count`+1; 409 `SERVICE_NOT_AVAILABLE` unless status ACTIVE | `office.catalog.read` + `office.ticket.manage` |
| `POST ticket-template-defs/{id}/use` | creates ticket and one job per predefined job; `usage_count`+1; 409 `TEMPLATE_NOT_AVAILABLE` unless ACTIVE | `office.ticket_template.read` + `office.ticket.manage` (+ `office.job.manage` if the template has jobs) |
| `POST job-card-defs/{id}/use` | creates a job and one task per step; `usage_count`+1; 409 `JOB_CARD_NOT_AVAILABLE` unless ACTIVE | `office.job_card.read` + `office.job.manage` + `office.task.manage` |
| `POST document-records/{id}/versions` | appends to `versions` (seeds history with the initial version), bumps label `vN`, updates `size_bytes`, writes activity and audit events | `office.document_library.manage` |
| `POST timesheet-entries/{id}/submit` | DRAFT or REJECTED -> SUBMITTED, clears approver | `office.timesheet.manage` |
| `POST timesheet-entries/{id}/approve`, `/reject` | SUBMITTED -> APPROVED / REJECTED, stores approver, time, optional note | `office.timesheet.approve` |
| `POST communication-records/{id}/entries` | appends `{kind, summary, actor, occurred_at}` to `history` | `office.communication.manage` |
| `POST communication-records/{id}/follow-up-done` | status COMPLETED, clears `follow_up_date`, appends a NOTE history entry | `office.communication.manage` |
| `GET automation-rules/{id}/runs` | latest runs (limit 20, max 100) | `office.automation.read` |
| `POST automation-rules/{id}/run` | creates a QUEUED run (trigger MANUAL), `run_count`+1, sets `last_run_at`; 409 `AUTOMATION_NOT_RUNNABLE` if rule is DRAFT | `office.automation.manage` |
| `POST automation-rules/{id}/runs/{run_id}/outcome` | QUEUED -> SUCCESS or FAILED with message; bumps `success_count`/`failure_count`; 409 `RUN_ALREADY_FINISHED` otherwise | `office.automation.manage` |
| `POST automation-rules/{id}/pause`, `/resume` | pause: ACTIVE or ERROR -> PAUSED; resume: PAUSED, DRAFT or ERROR -> ACTIVE; else 409 `AUTOMATION_STATE_INVALID` | `office.automation.manage` |

### Work tab read endpoints (`work_router.py`)

| Path | Permission |
|---|---|
| `GET insights/work-overview` | `office.project.read` and `office.ticket.read` |
| `GET work/{clients,projects,tickets,jobs,tasks}`, `GET work/<kind>/{id}`, `GET work/<kind>/{id}/linked`, `GET insights/work-<kind>` | `office.client/project/ticket/job/task.read` |
| `GET work/recurring`, `/{id}`, `/{id}/occurrences`, `GET insights/work-recurring` | `office.recurring.read` |
| `GET work/approvals`, `/{id}`, `GET insights/work-approvals` | `office.approval.read` |
| `GET work/team`, `work/team/{user_id}`, `GET insights/work-team` | `office.workload.read` |
| `GET work/calendar` (`start`, `end` required, max 62 days, else 422), `GET insights/work-calendar` | `office.calendar.read` |

Migration `office_0001` registers permission keys (read/create/update/delete/manage, plus `approve` and `run`) for resources `catalog, ticket_template, job_card, document_library, timesheet, meeting, communication, automation, activity, settings`. Workspace admin/manager and organization admin get all; member roles get read. Downgrade drops the tables and keeps the permissions.

## Business Rules

| Rule | Detail |
|---|---|
| Auto numbering | `code`/`entry_no`/`ref_no` assigned on create: SVC-1001, TMP-1001, JOB-1001, TS-1001, COM-001, AUT-001, SET-001 (next number per workspace) |
| Create defaults | timesheet `user_id`, meeting `organizer_user_id`, communication/setting/automation `owner_user_id` default to the caller; a new communication seeds `history` with its first entry |
| Client link | `client_id` on documents, timesheets, meetings, communications must be a client of the same workspace (404 `CLIENT_NOT_FOUND`) on create; PATCH does not re-check it |
| Assignee link | `use`/`request` flows require the chosen assignee to be an ACTIVE workspace member; PATCH does not re-check owner/assignee columns |
| Timesheet state machine | DRAFT or REJECTED -> SUBMITTED -> APPROVED or REJECTED; any other transition is 409 `TIMESHEET_STATE_INVALID`; hours must be > 0 and <= 24 |
| Meeting | `ends_at` must be after `starts_at` on create and update; action items are JSON objects with status (OVERDUE derived when open and past `due_date`) |
| Library "use" flows | create real ticket/job/task rows through `instantiate.py` using the core reference-code generators (TKT/JOB/TSK), increment the usage/request counter in the same transaction, write an `office_activity_events` row |
| Automation | no executor exists; "Run Now" only records a QUEUED run; outcomes are set manually through the outcome endpoint |
| Documents | version label increments `v1 -> v2`; `DEFAULT_STORAGE_QUOTA_GB = 50` is a constant used for the storage meter |
| Optimistic lock | PATCH with `version`; mismatch is 409 |
| Audit | custom actions write `office_activity_events`; document version and timesheet transitions also call `record_audit_event` |

## Known Gaps and Partial Areas

| Area | Status (verified in code) |
|---|---|
| Library tab (legacy key `library`) | still in the tab strip; renders the generic placeholder |
| Reports tab (legacy key `reports`) | legacy quick view only; the 09.20 Reports mock is delivered by the top-level Reports section (`09-reports.md`), not by this workspace tab |
| Documents | metadata register only: `file_id` is stored but not linked to `files_documents`; no upload, download or share; the "Upload Document" and "New Version" actions record metadata and `size_bytes` entered by the user |
| Communications | attachments are names only; no email/WhatsApp sending or inbound sync |
| Automation | no execution engine for `office_automation_rules`; `next_run_at` is never computed; the legacy `office_advanced` automation model is separate and unused by this tab |
| Settings | History tab shows `version`, created and updated metadata only; no per-change store; values are a register, not enforced by other Office services |
| Activity Log | no export, no comment store, no "view full history" |
| Meetings split | the Office Meetings tab and Calendar tab use `office_meeting_records`; the global shell Calendar/Today use the legacy `office_advanced.meetings` table (`/office/workspaces/{id}/advanced/meetings`), so meetings created in the two places are not shown in each other |
| Validation | PATCH does not re-validate client or assignee membership (create does) |
| Work-tab omissions | not modelled and therefore absent: project budget/milestones/tags, ticket comments/documents counts and SLA policy lookup (SLA state is derived from `due_at`; `office_sla_*` is not consulted), per-job checklist items (checklist = linked tasks), task subtasks/progress, approval type/priority/due date/attachments/"Request Changes", team email/phone/department, "On leave"/"Offline" availability, KPI trend arrows |
| Audit doc staleness | `docs/mockscreen-wiring/office.md` section 6 still suggests moving tabs under a "More" menu and counts 12 legacy + 10 new tabs; the shell already collapses overflow into "More" (`OverflowTabs`) |
| Tab count | 22 tabs are registered for OFFICE; the strip relies on the "More" overflow menu |

## Deviations From Earlier Specs

| Earlier spec | Software does instead |
|---|---|
| `spec/05-office/advanced/02-timesheets-time-tracking.md` (started_at/ended_at, duration_minutes, timers, project/ticket/job/task FKs, rates) | one entry per day with `hours` (0-24, 2 decimals), `work_type`, `billing_type`, free-text `project_name`, optional generic `linked_record_type/id`; no timer, no rates; status flow DRAFT/SUBMITTED/APPROVED/REJECTED |
| `spec/05-office/advanced/06-automation-execution-and-safety.md` (execution records with rule version, correlation id, retry count, loop prevention, idempotency; statuses Running, Partially Succeeded, Cancelled, Skipped) | runs have only QUEUED/SUCCESS/FAILED, message and trigger source; no executor, retries, loop prevention or correlation ids |
| `spec/05-office/advanced/07-activity-log.md` (actor types, sources, correlation id, before/after summary) | read-only view over `office_activity_events` with category derived from event-type text; before/after status only when present in event metadata |
| `spec/05-office/advanced/08-reports.md` (workspace-scoped saved report definitions with schedule and visibility) | no Office-workspace report builder; reports are organization-level (`reports_screens`) and the Office `reports` tab is the legacy quick view |
| `spec/05-office/advanced/09-office-settings.md` (typed areas: general, numbering, statuses, assignment, SLA, documents...) | generic register `office_setting_defs` (module, JSON value, items, rules, linked modules); not read by numbering, SLA or assignment code (numbering prefixes are hard-coded) |
| `spec/05-office/library/05-documents.md`, `06-document-versioning.md`, `07-document-linking-and-attachments.md` | metadata register with JSON version history and no binary storage or link table; version notes only |
| `spec/05-office/library/03-ticket-templates.md`, `09-template-versioning.md` | templates are editable rows with `usage_count`; no template versioning or published/draft revisions (status ACTIVE/INACTIVE/DRAFT only) |
| `spec/05-office/library/02-service-catalog.md`, `04-job-cards.md` | catalog and job cards are workspace tables; pricing is one price plus a type; SLA is whole days; checklists and steps are JSON lists |
| `spec/01-shell-navigation/06-workspace-tabs-and-wrapping.md` (tabs wrap to a second row) | `OverflowTabs` keeps a single row and collapses extra tabs into a "More" menu |
| `spec/05-office/core/*` and `spec/05-office/operations/*` (separate overview, calendar and SLA modules) | the legacy `calendar-sla` key is relabelled "Calendar"; SLA content is not a separate tab; the work tabs read through `/work/*` aggregate endpoints |
