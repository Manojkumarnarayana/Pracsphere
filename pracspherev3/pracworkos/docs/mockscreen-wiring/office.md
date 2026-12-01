# Office workspace (09.xx) - mock screen wiring audit

Slug: `office` (backend package `office_screens`, frontend `frontend/web/src/domains/office/`,
migration `office_0001`, down_revision `20260927_0030`).
Scope: workspace screens (`/office/workspaces/{workspace_id}/...`, workspace type `OFFICE`).

## 1. Mock list vs. existing code

| Mock | Existing before this work | Status |
|---|---|---|
| 09.00 Overview, 09.01 Clients, 09.03 Projects, 09.04 Service Tickets, 09.05 Jobs, 09.06 Tasks, 09.07 Recurring, 09.08 Approvals, 09.09 Team & Workload, 09.10 Calendar | Legacy quick-create tabs `overview, clients, projects, service-tickets, jobs, tasks, recurring, approvals, team-workload, calendar-sla` backed by `office_core` / `office_operations` | Rebuilt as full screens (section 7) |
| 09.11 Service Catalog | Legacy `office_library` list/create only (`/library/service-catalog`), no UI route/tab | Implemented |
| 09.12 Ticket Templates | Legacy create/list only | Implemented |
| 09.13 Job Cards | Legacy create/list only | Implemented |
| 09.14 Documents | `office_library` document requirements/slots, no register | Implemented (metadata register) |
| 09.15 Timesheets / Time Tracking | `office_advanced` time entries (create/patch, no UI route) | Implemented |
| 09.16 Meetings & Notes | `office_advanced` meetings | Implemented |
| 09.17 Communications | `office_advanced` communications log | Implemented |
| 09.18 Automation | `office_advanced` automation definitions/runs (engine) | Implemented (rule library + run log) |
| 09.19 Activity Log | `office_advanced` activity events (written by legacy services) | Implemented (read-only view + insights) |
| 09.20 Reports | `office_advanced` saved reports, `reporting_analytics` | Skipped: owned by the Reports domain (`reports_screens`) |
| 09.21 Settings | `office_advanced` key/value `office_settings` | Implemented (settings register) |

The legacy `office_library` / `office_advanced` tables keep working unchanged (their endpoints are untouched). The new
screens use new tables so that every mock column (SLA, pricing, usage counts, soft delete, optimistic version...) is
persisted. Nothing is copied between legacy and new tables; the legacy Library/Advanced UI is simply no longer reachable
for the keys below because the registrations use `override: true`.

## 2. What was built

### Screens (tabs, in order after the legacy tabs: `order` 200..290)

| Tab key | Label | Page |
|---|---|---|
| `service-catalog` | Service Catalog | KPI row (6), filters, table, detail panel (required documents, owner, "Create Ticket", Edit), insights: by category, SLA overview (from open service tickets), popular services |
| `ticket-templates` | Ticket Templates | KPIs, filters, table, tabbed detail (Details / Jobs-Checklist / Assignment), "Use This Template" (creates ticket + predefined jobs), insights: category donut, SLA distribution, top used, auto-assignment |
| `job-cards` | Job Cards | KPIs, filters, table, tabbed detail (Details / Steps / Documents / Dependencies), "Use This Job Card" (creates job + one task per step), insights: category, duration, common dependencies, top used |
| `documents` | Documents | KPIs, filters + date window, table, detail (Details / Version History), new-version action, insights: category, type, recent uploads, storage |
| `timesheets` | Timesheets / Time Tracking | All/Week/Month/Custom window, KPIs, filters, table, detail with Submit / Approve / Reject / Edit, insights: hours by type, billable trend, utilisation, missing/pending |
| `meetings` | Meetings & Notes | date window, KPIs, table, tabs (Details / Agenda / Minutes / Action Items editable inline / Linked Work), Join Meeting, insights |
| `communications` | Communications | type tabs with counts, window, KPIs, table, detail (history timeline, attachments, Reply / Log Call / Add Note / Mark Follow-up Done), insights |
| `automation` | Automation | KPIs, filters, table, tabbed detail (Details / Conditions / Execution Log / Notifications), Run Now / Pause / Activate / Edit, insights |
| `activity-log` | Activity Log | category tabs with counts, user/module filters, date window, read-only table, detail with before/after status, insights |
| `settings` | Settings | KPIs, filters, table, tabbed detail (Details / Rules / History / Linked Modules), configured items editor, insights incl. roles by access level |

Deep links: `/workspaces/<id>/<tab>/<recordId>` preselects a record.

### Data source rules
No static records anywhere: every table, KPI, chart and list comes from the endpoints below via react-query.
User names are resolved from `GET /identity/workspaces/{id}/members`; clients from `GET /office/workspaces/{id}/clients`.

## 3. Backend

Migration `backend/migrations/versions/20261008_office_screens.py` (`office_0001`) creates 10 tenant tables with
`screen_table` (organization_id GUC default, composite workspace FK, RLS):
`office_catalog_services`, `office_ticket_template_defs`, `office_job_card_defs`, `office_document_records`,
`office_timesheet_entries`, `office_meeting_records`, `office_communication_records`, `office_automation_rules`,
`office_automation_rule_runs`, `office_setting_defs`. It also registers permission keys for the resources
`catalog, ticket_template, job_card, document_library, timesheet, meeting, communication, automation, activity, settings`
(+ `approve`, `run`). Most `office.*` keys already existed, so role grants are reused (insert is idempotent).
Downgrade drops the tables and deliberately keeps the permissions.

Permissions: reads `office.<resource>.read`, writes `office.<resource>.manage` (resources above; document register =
`office.document_library`, settings = `office.settings`); timesheet approve/reject = `office.timesheet.approve`;
"use" endpoints additionally need `office.ticket.manage` / `office.job.manage` / `office.task.manage`.

Endpoints (all under `/api/v1/office/workspaces/{workspace_id}`):

* CRUD kit (list `?q=&sort=&limit=&offset=&<filters>`, POST, GET /stats, GET/PATCH/DELETE `/{id}`, POST `/{id}/restore`) for
  `catalog-services`, `ticket-template-defs`, `job-card-defs`, `document-records`, `timesheet-entries`, `meeting-records`,
  `communication-records`, `automation-rules`, `setting-defs`.
* `GET {timesheet-entries|meeting-records|communication-records|document-records}/search` - list plus `date_from`/`date_to`.
* `GET insights/{catalog|ticket-templates|job-cards|documents|timesheets|meetings|communications|automation|settings|activity}`
  (`timesheets|meetings|activity` accept `date_from`/`date_to`).
* `GET activity-events`, `GET activity-events/{id}` (read-only view of `office_activity_events`; category derived from event type).
* Actions: `POST catalog-services/{id}/request`, `POST ticket-template-defs/{id}/use`, `POST job-card-defs/{id}/use`,
  `POST document-records/{id}/versions`, `POST timesheet-entries/{id}/{submit|approve|reject}`,
  `POST communication-records/{id}/entries`, `POST communication-records/{id}/follow-up-done`,
  `GET automation-rules/{id}/runs`, `POST automation-rules/{id}/{run|pause|resume}`,
  `POST automation-rules/{id}/runs/{run_id}/outcome`.

Bespoke rules (all unit tested): auto numbering (`SVC-1001`, `TMP-1001`, `JOB-1001`, `TS-1001`, `COM-001`, `AUT-001`,
`SET-001`), timesheet state machine (DRAFT/REJECTED -> SUBMITTED -> APPROVED/REJECTED), hours 0-24, meeting end after start,
client must belong to the workspace, assignee must be an active member, `use` flows create real tickets/jobs/tasks and bump
usage counters in one transaction, automation run/pause/resume guards, activity events written for these actions.

## 4. Verification

* `backend/.venv/Scripts/python -m pytest tests/test_office_screens.py -q` -> 44 passed (helpers, schemas, route table, route
  contract with fake principal, state rules with stub session, insight SQL compiled against the PostgreSQL dialect,
  `use` flows). No DB tests were run: there is no disposable PostgreSQL on this machine
  (`PRACWORKOS_TEST_DATABASE_URL` unset).
* `alembic upgrade 20260927_0030:office_0001 --sql` and the downgrade SQL generate cleanly (10 CREATE / 10 DROP TABLE).
* `pnpm --filter pracworkos-webfrontend exec tsc -b`: no errors in `src/domains/office/`. Total is 289 vs the documented 287
  because other domains' in-progress files (`domains/projects/catalog.generated.ts`, `domains/service/catalog.generated.ts`)
  currently fail to import `./types`; none are from this domain.
* SSR smoke render (vite `ssrLoadModule`, `openapi-fetch` + api client stubbed, axios adapter serving fixtures generated from
  the backend Read schemas): all 10 pages render rows, the detail panel (via `recordId`) and the insight cards with no
  failing queries. Not covered: interactive behaviour in a real browser and non-default antd tab bodies.

## 5. Not done / known limitations

* 09.20 Reports is left to the Reports domain.
* Documents is a metadata register. Binary upload/download/share is not wired to `files_documents`; `file_id` is stored for a
  later link. "Download"/"Share" buttons from the mock are therefore not shown.
* Communications attachments are file names only (no upload).
* Automation: "Run Now" queues a `QUEUED` run; there is no executor behind these rules (the legacy `office_advanced`
  engine has a different rule model). Outcomes can be reported via the outcome endpoint (UI: "Mark success/failed").
* Settings: "History" shows version/created/updated metadata only; no per-change history store.
* Activity Log: Export button from the mock is not implemented; "Add Comment"/"View Full History" not implemented
  (no comment store).
* Documents storage quota is a constant (`DEFAULT_STORAGE_QUOTA_GB = 50`).
* PATCH does not re-validate `client_id` workspace membership or assignee membership (only create and `use` do).

## 6. Integrator requests

* `alembic merge heads` (this revision: `office_0001`, based on `20260927_0030`).
* Run the full pytest: `tests/test_mockscreen_foundation.py::test_empty_stubs_are_skipped_not_fatal` now fails because the
  `projects` stub has a router (another domain); unrelated to Office.
* The Office tab strip is now long (12 legacy + 10 new). Consider moving the new tabs under a "More" menu as in the mocks
  (shared `WorkspacePage.tsx`; not edited here).
* Legacy `OfficeLibraryPage`/`OfficeAdvancedPage` keys `service-catalog, ticket-templates, job-cards, documents, timesheets,
  meetings, communications, automation, settings` are shadowed by `override: true`; the legacy `activity`/`reports` keys are
  untouched.
* `cryptography` is missing from `backend/.venv`, so `app.main` cannot be imported in this environment (pre-existing).

## 7. Work screens 09.00-09.10 (rebuilt)

The ten primary Office tabs keep their legacy keys (and tab positions) and are overridden from `domains/office/index.ts`
(`override: true`; labels follow the mocks: "Tasks / Todos", "Calendar"). Legacy pages in `frontend/web/src/modules/office/*`
are untouched but no longer reachable for these keys.

| Mock | Tab key | Page | Contents |
|---|---|---|---|
| 09.00 Overview | `overview` | `OverviewPage` | 5 KPI cards, Open Work (All/Projects/Tickets/Jobs/Tasks tabs), Upcoming Deadlines, Team Utilisation, Recent Activity, Recurring Work, Quick Actions (create drawers for ticket/project/job/client/task) |
| 09.01 Clients | `clients` | `ClientsPage` | KPIs, status tabs with counts, search, table with project/ticket/job open counts, detail (linked projects/tickets/jobs), create/edit, activate/inactive/archive |
| 09.03 Projects | `projects` | `ProjectsPage` | 6 KPIs, status tabs, client/owner/status filters, table (progress derived from linked jobs+tickets+tasks, deadline + days left), detail panel (overview, linked jobs/tickets/tasks, reassign owner, hold/complete/activate/archive), insights (owner load, status, recent activity) |
| 09.04 Service Tickets | `service-tickets` | `TicketsPage` | 6 KPIs, status tabs, priority/owner/client/status filters + due-date range, SLA column (from `due_at`), jobs done/total, detail (details/jobs/tasks, reassign, Mark in progress/Resolve/Close/Reopen) |
| 09.05 Jobs | `jobs` | `JobsPage` | 6 KPIs, tabs, filters + date range, source (Ticket/Project/Manual), checklist = linked tasks done/total, detail with checklist tab and status actions |
| 09.06 Tasks / Todos | `tasks` | `TasksPage` | 5 KPIs, All/My/Team/In Progress/Completed tabs, filters + date range, related-to chip, detail (status select, reassign, Mark as Completed) |
| 09.07 Recurring | `recurring` | `RecurringPage` | 6 KPIs, cycle tabs (Monthly/Quarterly/Yearly derived from frequency+interval, Active, Paused), table with next run / last run / generated count, detail (runs list, Run Now, Pause/Resume, reassign), insights (frequency donut, 6-month execution trend, upcoming cycles) |
| 09.08 Approvals | `approvals` | `ApprovalsPage` | 6 KPIs, All/Awaiting Me/Pending/Approved/Rejected/Cancelled tabs, type/approver/requester filters + date window, stage stepper, history, Approve/Reject with comment for the current-stage approver, create with 1-2 stages and an optional related ticket/project/job |
| 09.09 Team & Workload | `team-workload` | `TeamPage` | 5 KPIs, availability tabs, role filter, workload bars, member detail (workload by type, assigned work), insights (distribution donut, capacity vs workload, status overview) |
| 09.10 Calendar | `calendar-sla` | `CalendarPage` | 6 KPIs, Day/Week/Month views with prev/next/today, mini month, type + assignee filters, event detail (Mark Done / Run Now / open record), upcoming events/deadlines/recurring, event breakdown, New Event (creates a meeting record) |

### Backend
New read-only module files in `office_screens/`: `work_service.py` (queries, pure helpers) and `work_router.py`
(registered through `routers` in `router.py`). No migration, no new tables (current head `auth_session_org_0001` is untouched).
Endpoints (all `GET`, under `/api/v1/office/workspaces/{workspace_id}`; permission = existing `office.<resource>.read`):

* `work/{clients|projects|tickets|jobs|tasks}` list: `q, tab, status, priority, assignee, client_id, project_id, overdue, due_from, due_to, sort, limit, offset` -> `{items,total,limit,offset}` (enriched rows: client name, job/ticket/task counts, progress, SLA/days-left, source, related ref).
* `work/{kind}/{id}`, `work/{kind}/{id}/linked` (linked jobs/tickets/tasks/projects), `insights/work-{kind}` (KPI numbers + breakdowns).
* `work/recurring`, `work/recurring/{id}`, `work/recurring/{id}/occurrences`, `insights/work-recurring`.
* `work/approvals` (+ `requester`, `record_type`, tab `mine`), `work/approvals/{id}`, `insights/work-approvals`.
* `work/team`, `work/team/{user_id}`, `insights/work-team`; `work/calendar?start&end&assignee&event_type` (meetings, job/task/ticket due dates, recurring next runs), `insights/work-calendar`; `insights/work-overview`.

Writes reuse the existing endpoints: `POST/PATCH /clients|projects|service-tickets|jobs|tasks`, `POST/PATCH /operations/recurring`
(+ `/generate`), `POST /operations/approvals` (+ `/decision`), `POST /meeting-records`.
Bug fixed in `office_core/service.py` `update_record`: PATCH returned HTTP 500 (`MissingGreenlet` on the expired `updated_at` while serialising); it now refreshes the row after the flush.

### Derived / constant values (no column behind them)
* Team workload % = open items (projects owned + jobs + tickets + tasks + pending approvals) / `CAPACITY_ITEMS` (15); Available < 80%, Busy 80-100%, Overloaded > 100%. "On leave"/"Offline" availability and weekly hours are not modelled.
* Project progress = finished linked jobs+tickets+tasks / all linked items.
* Ticket SLA state comes from `due_at` (breached when open and overdue); the legacy `office_sla_*` policies are not consulted.
* Cycle labels: MONTHLY interval 3 = Quarterly, 12 = Yearly.

### Not in the data model (omitted, not faked)
Project budget/spent/milestones/tags/teams, ticket pipeline + comments/documents counts, job time tracking and per-job checklist items (the checklist is the linked tasks), task progress %/tags/checklist/subtasks, approval type/priority/due date/attachments/comments/"Request Changes"/escalation, KPI trend arrows (no history store), team email/phone/department/reports-to, calendar milestones/statutory due-date category and a time-grid week layout (events are listed per day).

### Verification
* `backend/.venv/Scripts/python -m pytest tests/test_office_work_screens.py tests/test_office_screens.py tests/test_pw007_office_core.py tests/test_pw008_office_operations.py tests/test_mockscreen_foundation.py -q` (helpers, filter SQL, route table, validation, every query compiled for PostgreSQL).
* Live check against the throwaway PostgreSQL 17 (`pwtest`): every endpoint above returns 200 with seeded data; Playwright (Chromium, 1600x1000) opens all ten tabs with no console/page/HTTP errors and exercises create/status/approve/run flows.
* `npx tsc -b`: no errors in `src/domains/office/`; `npx vite build` succeeds.

### Integrator notes
* The kit `FormDrawer` (`domains/kit/FormDrawer.tsx`, shared file, not edited) does not forward the `value`/`onChange` props that `Form.Item` injects into its inner `FieldInput`, so typed values never reach the form (required-field errors even when filled). The Office screens therefore use `domains/office/OfficeFormDrawer.tsx` (same API, controls wired); this also fixes the 09.11-09.21 screens. Other domains using the kit drawer / `ResourcePage` should get the same fix in the kit.

## Visual fidelity pass (2026-10-22)

Compared every page with its PNG at 1536x1024 and reworked the bodies. Screenshots: agent scratchpad `fidelity/office/final/`.

* Shared list layout (`ListDetailScreen.tsx`): 24px page gutter (bodies were flush against the sidebar), one toolbar row with pill tabs (with counts), filters, a "Date Range" popover, compact search and the primary "+ New ..." button, a bordered table card (kit `dk-table`), sortable columns (server `sort`), `MoreVertical` row menu, "Showing 1 to 10 of N <noun>" pagination with a page-size picker, and a right-hand detail panel that opens on the first row by default (the mocks always show it). New props: `autoSelect`, `itemNoun`, `onPageItems`, `insightsPlacement` (Team & Workload shows its charts above the table, as in the mock). Every page that uses `ListDetailScreen` gets these changes.
* KPI tiles use the kit `KpiCards` with lucide icons. Status and priority pills use the kit `StatusTag`, with Office wording per kind (`WorkStatus`): for jobs, PLANNED shows as "Open" and BLOCKED as "On Hold"; for tickets, NEW shows as "Open"; for tasks, TODO shows as "Not Started". Dates are shown as "30 Sep 2026" (`format.ts`, unit tested).
* Overview: Open Work and Upcoming Deadlines tables with type icons, Team Utilisation table (member, role, workload bar, open / capacity, %), Recent Activity feed with icons and relative times, tinted Quick Actions, Recurring Work list.
* Jobs: Checklist "3 / 5" + bar, Time "2h / 5h" and Updated columns. The detail panel shows priority flag, client (View Client), source, status, assignee, due date, checklist progress and time progress, then Details (description + latest comment) / Checklist (tick to complete) / Comments / Documents tabs, with Mark as In Progress / Log Time / Add Comment actions. Checklist, comments, documents and time come from the Jobs-section API (`/jobs/{id}`, `/jobs/checklist-items`, `/jobs/comments`, `/jobs/documents`, `POST /jobs/time-entries`, `POST /jobs/comments`).
* Backend (read side only): `office_screens.work_service.job_section_extras` joins `jobs_checklist_items`, `jobs_time_entries`, `jobs_job_meta.estimated_minutes`, `jobs_comments` and `jobs_documents` into `GET /work/jobs` rows (`checklist_total`, `checklist_done`, `time_logged_minutes`, `estimated_minutes`, `comment_count`, `document_count`). Test: `tests/test_office_work_screens.py::test_job_section_extras_joins_checklist_time_comments_documents`. When an older backend leaves these fields out, the page reads them per visible row from `GET /jobs/{id}`.
* Service Tickets: SLA text and an elapsed-window bar (derived from created_at to due_at), "Latest Update" taken from the office activity log for the record. Tasks: "Today 10:00 AM" due cells, Related To cell, panel with Mark as Completed. Projects: letter tiles, progress bar, red deadline pill, panel with overall progress, Basic Information, Linked Work tiles and completion stats. Clients: letter tiles, contact column, linked-work tiles.
* Navigation: the Office tab label is "Tasks / Todos", and Reports now comes before the More menu.

### Mock elements left out (no data in the model)
* Jobs: the "Service" source value and an "All Sources" filter (`/work/jobs` has no source filter), row checkboxes and bulk actions.
* Tickets: Pipeline column and filter, and the Documents / Comments tabs (office tickets have no comment or document tables; `svc_*` belongs to the Service Tickets section).
* Tasks: Progress, Tags, the Checklist / Time / Subtasks tabs, and Log Time / Add Comment (`office_tasks` has none of these).
* Projects: Team avatars, Milestones, Budget / Spent, the Budget KPI, Upcoming Milestones, and Tags.
* KPI deltas (for example "12% vs last period"): no insights endpoint returns figures for an earlier period.
* Overview Team Utilisation shows open items against the fixed `CAPACITY_ITEMS = 15`. With the current seed every member is above 200%, so the bars are red.
* Reports (09.20) still renders the legacy `office_advanced` summary. The mock's report register (saved reports, types, schedules, charts) belongs to the Reports domain.

### Second pass (2026-10-22): the remaining Office screens

Reworked 09.07, 09.08, 09.10-09.21 page by page against the PNGs. Screenshots: agent scratchpad `fidelity/office2/` (`v2_*` / `v3_*`).

* Shared (`ListDetailScreen.tsx`, `panels.tsx`, `format.ts`, `office.css`): the detail panel now spans the table and the insight row (insights render in the main column, as in every mock); new props `cardTitle` + `cardToolbar` (titled table card with the toolbar inside, or only the search box in the title row), `searchMode="icon"` (search button that expands, keeps crowded toolbars on one row), `toolbarLead`, `insightsColumns` (3 or 4 cards in a row) and tab `group` gaps. New blocks: `PanelHead` (status pill, icon tile, title, `# REF`, aside chip), `PanelTabs`, `ActionGrid`, `DaysPill`, `CheckRows`, `DocTags`, `RankList`, `LineChart` (lines + optional bars), `VBars`, `IconTile`, `AvatarStack`, `chipColorFor` / `hexColorFor` (stable category colours). `DuplicateButton.tsx` copies a template / job card through its normal create endpoint (saved as a draft). Pure helpers `daysUntil`, `formatTime`, `formatDuration`, `upcomingRuns`, `ordinal`, `bucketLabel` are unit tested in `tests/unit/officeFormat.test.ts`.
* Every page: KPI tiles with lucide icons, Office wording and colours for statuses, ID / two-line title cells, icon rows in the detail panel, underlined panel tabs with counts and a two-column action grid with icons.
* Recurring: Cycle/Type chip (creates job / task / ticket), "24th" schedule, panel with Next Run (red when within 2 days), Last Run + last occurrence status, Linked Jobs, Details / Runs / Schedule tabs and Upcoming Executions projected from the rule (`upcomingRuns`). Execution trend is a line chart.
* Approvals: stage track (Submitted + every stage, done / current / rejected), decision history, green Approve / red Reject, current-stage approver.
* Calendar: rebuilt as the mock's three-column layout: mini month with event dots, "Upcoming Events" agenda grouped by day, and an hourly time grid (events positioned by time, overlapping events share the column, more than three collapse to "+N"); the side panel opens on the next meeting. Bottom: deadlines and recurring work with day pills, event breakdown donut.
* Timesheets: period switch (All / This Week / This Month) plus a date-range picker, titled "Timesheet Entries" card, Team Utilisation as ranked bars (billable share), missing / pending list with pills.
* Service Catalog, Ticket Templates, Job Cards: titled card (catalog), category chips, SLA / duration bars, ranked top-used lists, Duplicate (templates, job cards).
* Documents: file-type icons (PDF / Excel / Word / image), origin pill, panel with type tile, version history feed, type bars and storage usage.
* Meetings: two-line date/time, type colours, participants avatar stack, Details / Agenda / Minutes / Action Items / Linked Work tabs, upcoming list with "In N days".
* Communications: channel chips and icons, "Today" / overdue follow-up pills, history feed with channel icons, attachment tiles, Reply / Log Call / Add Note / Follow-up Done, follow-up trend bars.
* Automation: rule panel (ID + status, trigger, condition, action, success rate, linked workflow), recent executions list, execution trend (bars + total line), upcoming actions with day pills.
* Activity Log: action and module chips, two-line time, `AC-xxxxxxxx` display id (the log has no sequence number), panel with before / after status and "Open Related Item" (deep link to the record), trend bars, most active users.
* Settings: titled "Office Settings" card, configured items list with colour dots, ranked channels / roles, recent updates with module icons.
* Reports (09.20): new `ReportsPage.tsx` registered for the `reports` key (overrides the legacy `office_advanced` summary). It reuses the Reports domain client (`domains/reports/api.ts`, not edited): KPIs from `GET /reports/overview?workspace_id=<office>` (with the real change vs the previous period), an "Office Reports" register of saved reports whose workspace is this one, work-by-type donut, created / completed trend, and schedules linked to the workspace. With no saved reports it shows an empty state with the ready-made report list linking to the builder.
* Team utilisation: the model has no working hours, capacity or per-member estimate, so the fixed `CAPACITY_ITEMS = 15` is now shown honestly: "Open vs Target" bars read "33 / 15", the Overview card is "Team Workload" with an "of Target" column, the KPI is "Team Load vs Target", and the Team page chart is "Open Items vs Target" (items, not percentages) with a note.

#### Left out (no data in the model or the seed)
* Row checkboxes / bulk actions, KPI deltas (except Reports), "More Filters" and column pickers.
* Recurring: reference numbers (REC-1001), service column, comments, checklist. Approvals: reference, priority, due date, attachments and comments counts, Escalated KPI, "Request Changes". Calendar: participants' names on calendar events (only a count), reminders, linked checklist. Timesheets: comments. Meetings: share. Documents: download / share / move (no file storage behind `document-records`), "Related" and activity tabs. Templates / job cards: department and service filters. Settings: per-setting rules history beyond the current version. Reports: report status (Ready / Scheduled / Draft), per-report recipients, "Workload by Team Member" and "Top Clients by Report Volume" (no endpoint).
* Seed: the demo seed has no catalog services, ticket templates, job cards, automation rules, office settings or saved / scheduled reports, so those screens are empty in the demo; they were checked with screenshot-only fixtures (Playwright route mocks, nothing written to the database).
