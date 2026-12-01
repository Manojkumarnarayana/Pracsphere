# Projects (19.00 - 19.28) wiring audit

Slug: `projects` (top-level section `/projects`, organization scoped). Backend package `backend/app/modules/projects`
(the former empty stub), frontend `frontend/web/src/domains/projects`, migration
`backend/migrations/versions/20261008_projects_screens.py` (`projects_0001`, down_revision `20260927_0030`),
tests `backend/tests/test_projects_screens.py`.

## Mock vs. existing (before)

`backend/app/modules/projects` was a set of empty files; `/projects` rendered the four placeholder tabs from
`domains/sections.ts`. The legacy workspace-scoped `office_projects` (name/status/dates/owner only, no progress, health,
budget, type, tags...) is untouched and keeps serving the OFFICE workspace tab. The Projects section needs a much richer
record (progress, health, priority, budget, hours, archive state, template link...), so it gets its own organization-scoped
`prj_*` tables instead of overloading `office_projects` (see Design decisions).

| Mock | Tab key | Now |
|---|---|---|
| 19.00 Overview | `overview` | KPIs, project table (view=all), status donut, 90-day mini timeline, tasks donut, upcoming milestones, recent activity |
| 19.01 Active Projects | `active` | KPIs, table (view=active), status distribution, upcoming deadlines, timeline, owner workload, recent activity |
| 19.02 Completed Projects | `completed` | KPIs (success rate, avg duration, rating, archived docs), table (view=completed), completion trend, by-workspace donut, avg time line, outcomes |
| 19.03 Templates | `templates` | KPIs, template table with phase/task counts, detail panel (overview/phases/tasks/roles/checklists CRUD), Use Template (instantiates project + milestones + tasks + roles), category charts, recent |
| 19.04 My Projects | `my-projects` (extra tab) | KPIs, table (view=mine, with role), My Tasks counters, month calendar with due dates, status donut, upcoming milestones, activity |
| 19.05 Project Details | `details/<id>` (hidden) | header actions (Edit / Mark as Complete / More), KPIs, details, quick actions, team, milestone timeline, linked-records tabs, activity, links to every project-scoped tab (`?project=<id>`) |
| 19.06 Milestones | `milestones` | KPIs, CRUD table, status/by-month/upcoming panels, linked tasks in the detail drawer |
| 19.07 Tasks | `tasks` | KPIs, CRUD table, milestone link, subtasks + checklist progress in the detail drawer, panels |
| 19.08 Timeline / Gantt | `gantt` | per-project Gantt from tasks (grouped by phase) + milestone diamonds + today line, collapsible phases |
| 19.09 Board / Kanban | `board` | 5 lanes, drag & drop (and move select) persisting `status`/completion, filters, Add Task |
| 19.10 Team & Roles | `team` | KPIs, CRUD table, role/availability donuts, workload bars, responsibilities |
| 19.11 Jobs | `jobs` | KPIs, CRUD table, completion donut, by-type bars, upcoming |
| 19.12 Service Tickets | `tickets` | KPIs, CRUD table (auto TKT numbers), SLA state/performance, upcoming SLA deadlines |
| 19.13 Calendar | `calendar` | month/agenda calendar merging events, milestones, task deadlines and meetings; type toggles; add/delete events |
| 19.14 Dependencies | `dependencies` | SVG dependency graph, critical path, blocked tasks, summary donut, node table with predecessor/successor numbers, add/remove links (cycle and cross-project checks) |
| 19.15 Risks & Issues | `risks` | KPIs, CRUD table (auto RI-nnn), severity donut, probability x impact matrix, upcoming reviews |
| 19.16 Budget & Costs | `budget` | per-project planned/actual/committed/expenses/variance, trend, cost breakdown, variance chart, upcoming payments, cost entry CRUD |
| 19.17 Time Tracking | `time` | estimated vs logged, billable %, hours by member/month/task, top contributors, time entry CRUD |
| 19.18 Documents | `documents` | KPIs, CRUD table (link field, no file storage), folder overview, type donut |
| 19.19 Notes & Discussions | `notes` | KPIs, CRUD table, comment thread with "mark as decision", recent decisions |
| 19.20 Meetings | `meetings` | KPIs, CRUD table, agenda/minutes fields, decisions + action items (checkable), type donut |
| 19.21 Approvals | `approvals` | KPIs (incl. average approval time), CRUD table (auto APR numbers), Approve / Reject / Request Changes with note |
| 19.22 Change Requests | `changes` | KPIs (incl. budget impact), CRUD table (auto CR numbers), status donut, by-type chart, upcoming reviews |
| 19.23 Deliverables | `deliverables` | KPIs, CRUD table (auto DEL numbers), status donut, upcoming due, activity |
| 19.24 Progress & Health | `health` | KPI strip, health table with search/status/workspace filters, health summary of a chosen project, distribution charts |
| 19.25 Reports | `reports` | KPI strip and charts, Generate Report (persists a metrics snapshot), report list with Generate/Refresh and snapshot viewer |
| 19.26 Activity History | `activity` | server-fed feed (automatic + manual rows), filters, details panel, type donut, 7-day trend, recent approvals |
| 19.27 Archive | `archive` | archived projects with status/type/date filters, drawer (details/documents/activity), restore |
| 19.28 Settings | `settings` | 8 settings tabs backed by one table, usage-rule switches, "Load default settings", counters and distributions |

Tabs: all 28 screens are tabs in mock order (`order` 0..270), except `details` (hidden drill-down).

Mock-only decorations that are not wired: the sub-tab strips inside My Projects (List/Board/Timeline/Calendar/My Tasks/Documents/More)
and inside Project Details (the same destinations are reachable through the "go to" buttons with `?project=`), the sidebar
"Projects" sub-menu of 19.21/19.25/19.27 (the section tab strip is used), the "Upcoming Availability" grid of 19.10
(no availability calendar data exists), "Mentions" on 19.19, "Storage Used" on 19.27 (no file storage is attached; documents carry a `file_url` link),
"Download / Upload New Version" file actions, the "Export" button of 19.02, and PDF/Excel download of generated reports
(a report persists its snapshot; there is no renderer).

## Design decisions

* **Scope**: organization scoped (`OrganizationScreenMixin`, `scope="organization"`, RLS via `screen_table`), `workspace_id`
  is an optional validated link (projects and templates expose it in forms). Routes `/projects/<resource>`.
* **Own tables**: 24 `prj_*` tables (templates, projects, template_items, milestones, tasks, members, jobs, tickets, events,
  dependencies, risks, budget_entries, time_entries, documents, notes, note_comments, meetings, meeting_items, approvals,
  change_requests, deliverables, reports, activities, settings). Legacy `office_*` tables are not duplicated or modified; the
  Projects section's jobs/tickets/approvals are project-scoped records (the top-level Jobs, Service Tickets and Approvals
  sections remain owned by their own domains).
* **CRUD kit + catalogue**: `catalog.py` (generated from one spec, mirrored by `catalog.generated.ts`) drives models, schemas,
  routers, insights and the frontend list screens. Enums are `Literal` types server side; `*_id` references are create-only
  (immutable), codes (`PRJ-001`, `TKT-1001`, `RI-001`, `APR-001`, `CR-001`, `DEL-001`, `RPT-001`) are generated under an advisory
  lock and unique per organization; update schemas reject `null` for NOT NULL columns.
* **Reference safety**: foreign keys bypass RLS, so `hooks.make_before_create` verifies every referenced row (project,
  milestone, parent task, note, meeting, template) belongs to the caller's organization and (where applicable) the same project.
  Dependencies additionally reject self links, duplicates, cross-project endpoints and cycles.
* **Automatic activity**: `activity_hooks` installs a SQLAlchemy `before_flush` listener that writes `prj_activities` rows for
  creations and status / assignment / progress changes of the tracked entities, so Activity History and every "Recent activity"
  panel are fed without per-route plumbing. The feed endpoint resolves the actor from the user directory.
* **Analytics**: all aggregation is pure (`analytics.py`) and unit tested; `service.py` only fetches lightweight rows (cap 5000).
  Effective project state = COMPLETED/CANCELLED/ON_HOLD, else DELAYED when past due, else the stored health (ON_TRACK/AT_RISK/DELAYED).
  Budget variance = planned - (actual + committed + expenses) (matches the mock figures). Critical path = longest duration path.
* **Permissions**: `projects.<resource>.read|create|update|delete|manage` for each of the 24 resources, plus
  `projects.approval.decide` and `projects.report.generate`. Org admins/owners get everything; organization members get read on all
  resources and read+write on collaboration resources (tasks, members, jobs, tickets, events, dependencies, risks, budget entries,
  time entries, documents, notes, note comments, meetings, meeting items, deliverables, activities). Templates, settings, projects,
  approvals (decide), change requests and reports stay admin-managed.

## Endpoints added (prefix `/projects`)

CRUD for each of `templates, projects, template-items, milestones, tasks, members, jobs, tickets, events, dependencies, risks,
budget-entries, time-entries, documents, notes, note-comments, meetings, meeting-items, approvals, change-requests, deliverables,
reports, activities, settings`: `GET /`, `POST /`, `GET /stats`, `GET /{id}`, `PATCH /{id}` (optimistic `version`), `DELETE /{id}` (soft), `POST /{id}/restore`.

Reads: `GET /portfolio`, `/completed-summary`, `/my-projects`, `/project-list?view=all|active|completed|mine|archived`, `/health`, `/templates-overview`,
`/settings-overview`, `/gantt?project_id`, `/dependency-graph?project_id`, `/calendar?from&to&project_id`, `/budget-overview`, `/time-overview`,
`/team-overview`, `/ticket-overview`, `/risk-overview`, `/report-overview`, `/activity-feed`, `/insights/{path}`, `/projects/{id}/summary`.

Operations: `POST /projects/{id}/complete`, `/projects/{id}/archive`, `/projects/{id}/unarchive`, `/approvals/{id}/decision`,
`/templates/{id}/instantiate`, `/reports/generate`, `/settings/seed-defaults`.

Total 194 routes (`pytest tests/test_projects_screens.py::test_route_table_covers_every_resource_and_extras`).

## Verification

* `cd backend && .venv/Scripts/python -m pytest tests/test_projects_screens.py -q` -> 45 passed (route table, schemas, analytics, hooks with a stubbed
  session, operations, activity listener, and every service query built and compiled for the PostgreSQL dialect).
* `python -m alembic upgrade 20260927_0030:projects_0001 --sql` emits 24 tables, 48 RLS statements; `alembic heads` shows `projects_0001` as one of the heads.
* `pnpm --filter pracworkos-webfrontend exec tsc -p tsconfig.app.json --noEmit` reports no error under `src/domains/projects`.
* Not run: DB-backed tests (no disposable PostgreSQL), browser/e2e (the web build still lacks `openapi-fetch`; the API needs `cryptography`
  which is not installed in `backend/.venv`, so `app.api.router` cannot be imported here).

## Integrator requests

1. `alembic merge heads` (this branch adds `projects_0001`).
2. `tests/test_mockscreen_foundation.py::test_empty_stubs_are_skipped_not_fatal` asserts `projects` is an empty stub; it now has routes. Point it at a stub that is still
   empty (e.g. `recurring`) or assert `projects in included or skipped_empty`.
3. Permission namespace: new keys use `projects.*` (the foundation lists `office.project.*` for the legacy workspace entities). Remap in
   `migrations/versions/20261008_projects_screens.py` and `catalog.py` (`NAMESPACE` in `constants.py`) if a different namespace is preferred.
4. Run the full `pytest`; apply the migration to a disposable PostgreSQL and run a smoke pass of the screens once `openapi-fetch` / `cryptography` are installed.
5. Duplicate registration keys: this domain registers `overview, active, completed, templates` (replacing the placeholders) plus new keys
   `my-projects, milestones, tasks, board, gantt, team, jobs, tickets, calendar, dependencies, risks, budget, time, documents, notes, meetings, approvals, changes,
   deliverables, health, reports, activity, archive, settings, details` under `sectionKey: "projects"`; other domains must not register the same keys under that section.

## Visual fidelity pass (2026-10-22)

The page bodies of mocks 19.00 - 19.28 were reworked to look like the PNGs. No API, mutation, permission or route was removed.
There were no backend changes.

* New `visuals.tsx` holds the area building blocks:
  * `PjKpis` / `PjKpiCards`: tinted KPI tile, large lucide icon square, value above the label, coloured hint with a trend arrow.
    `PjKpiCards` is a drop-in replacement for the kit `KpiCards` in every projects screen.
  * `ProjectIcon`: coloured square with the project-type icon.
  * `AvatarStack`: team avatars with a "+N" chip, fed by `useProjectTeams()` (one bounded `members` fetch).
  * `ViewAll` links and `KebabButton` (the "..." row menu trigger).
  * `resourceIcon()`.
* `ProjectsTable`:
  * Adds the "#" column (row numbers carry across pages through `projectViewApi`), the icon + bold name cell, the Team avatar
    stack, an avatar-only Owner column, a Final Status column, progress bars coloured by state, a star rating and the "..."
    row menu.
  * The table title now sits inside the card with the toolbar right-aligned. This is CSS on the kit `ResourcePage` (`.pj-tbl`);
    the kit itself was not changed.
* Overview, Active, Completed and My Projects follow the mock grids:
  * Table plus right column with status donut, milestones and activity.
  * Timeline with a month header, grid and dashed today line.
  * Stacked workload columns and a 12-month completion trend.
  * Outcome list with icons, task links with count badges and a mini month calendar.
* Project Details (19.05):
  * Header with icon and actions. Section shortcuts moved into "More Actions".
  * Four KPI tiles, two-column details with icons, team with presence dots, milestone stepper, tabbed linked records,
    Project Snapshot, two-column Quick Actions and Recent Activity.
* Templates (19.03): numbered rows, "..." menu, segmented details tabs, icon key/value list, duration bars and recent list.
* `ListScreen` (Milestones, Tasks, Team, Jobs, Tickets, Dependencies, Risks, Documents, Notes, Meetings, Approvals, Changes,
  Deliverables):
  * Details now open in a right-hand panel as in the mocks (`layout="drawer"` keeps the drawer for lists embedded in a panel).
  * Adds the "#" column and an icon + bold label cell.
* Gantt (19.08): project header, stat strip, mock columns (owner, start, end, duration, status, progress), collapse chevrons.
* Board (19.09): tinted lanes with header counts and "+", cards with icon, tags, date and checklist icons, blocked banner.
* Budget (19.16): numbered table with icons and variance pills, plus a details panel laid out as amounts.
* Progress & Health (19.24): ring and paired-stat tiles, icon summary and a health indicator block.
* Text glyphs (arrows, the diamond, "- - Today") were replaced by lucide icons.

Mock elements not built:

* Mock elements with no API data: deltas "vs last month" on most tiles (only the counts the API returns are shown), per-row
  document counts on Completed, "Created By" on templates, and the Gantt dependency arrows (the links are only counted).
* Mock controls not built: the view switches and range pickers on Gantt and Board, the row checkboxes, and the Settings area
  table (Settings keeps its per-category tabs).
* Most seeded projects have status `ACTIVE`, which is not one of the project statuses (PLANNED, IN_PROGRESS, ...). Active
  Projects therefore lists only the two PLANNED rows.
* The seed has no tasks, milestones, members, templates, budget entries, risks, documents, meetings, approvals, change requests or
  deliverables, so those screens show their empty states.

## Re-verification with seeded data (2026-10-23)

The secondary screens (19.05 - 19.28) were screenshotted again against the "Prac Solutions" demo data and fixed where real rows
broke them:

* List screens with the right-hand details panel (Milestones, Tasks, Team, Jobs, Tickets, Risks, Documents, Notes, Meetings,
  Approvals, Changes, Deliverables) and the portfolio / budget / time / health / activity tables: the kit table's
  `scroll x: max-content` unwrapped every cell, so Dependencies, Linked Tasks, Status and Actions fell out of view. Inside
  `.pj-split` the table now fits the column; the record name and project link wrap. Side lists default to 10 rows.
* Board: lanes with 40+ cards now scroll inside the lane with a sticky header instead of making the page 6000px tall.
* Team & Roles: workload is one row per person, averaged over their projects (a person on several projects has one member row
  per project), so "Workload by Team Member" no longer shows the value of an arbitrary row; the response adds `people` and per-person `projects`
  (backend `analytics.team_overview`, test in `test_projects_screens.py`). Name cells show an avatar and e-mail.
* Calendar: Upcoming Events showed date-only items at "05:30 am" (UTC midnight in IST); all-day items now read "All day", with
  a date badge and type pill.
* Dependencies: the graph plots only linked items (unlinked ones are counted under it) and fits four levels; the table shows
  Task / Milestone instead of a status pill in Type, and predecessor / successor codes (T11, M2) instead of row numbers.
* Budget: Cost Breakdown and Variance by Project use compact rupee labels (`fmtMoneyShort`), so ₹12.4L fits the donut centre.
* Activity text stored as raw enums ("status changed to ON_TRACK") is humanised in every activity list.

Still missing: the seed has no generated project reports, so Reports shows an empty library and no progress trend.
