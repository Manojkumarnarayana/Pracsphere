# Recurring (23.00 - 23.29) wiring audit (round 2)

Slug: `recurring` (top-level section, organization scoped, route `/recurring`). Backend package
`backend/app/modules/recurring` (was an EMPTY stub, now auto-registered), frontend
`frontend/web/src/domains/work/recurring/` (registered from `domains/work/index.ts`, section key `recurring`),
migration `backend/migrations/versions/20261016_recurring_screens.py` (`recurring_0001`, down_revision
`personal_banking_merge_0001`), tests `backend/tests/test_recurring_screens.py`.

## Mock vs. existing (before)

* Round 1 (`docs/mockscreen-wiring/work.md`) built 7 tabs in `domains/work/recurring.tsx` (Overview, All Recurring,
  By Workspace, By Frequency, Upcoming, Templates, Settings) over `work_screens` routes `/recurring/summary|items|
  settings|templates`. The engine records live in `office_recurring_definitions` / `office_recurring_occurrences`
  (`office_operations`: DAILY/WEEKLY/MONTHLY + interval, `generate_occurrence` creates a task, job or ticket).
* Missing: series detail, calendar, per-frequency pages, generated work, execution history / failures (the engine
  never stores a failed run, no timing, no retries), paused / inactive / archive reasons, assignments (team,
  rotation, fallback), checklists, dependencies, linked work, reminder and escalation rules, exceptions, audit log,
  reports, a settings-rules register, custom schedules (last working day, nth weekday, specific dates, quarter-end).
* 23.01 - 23.04 existed but lacked owner, "in N days", bulk run / pause / activate, export and the grouped boards.

## Design decisions

* The engine tables stay untouched. Every new table is organization scoped (`OrganizationScreenMixin`, RLS
  `tenant_isolation`, soft delete) and carries `workspace_id` = the series' workspace (CRUD `before_create` hooks copy
  it after checking the series belongs to the caller's organization).
* `recurring_series_meta` is a lazily created 1:1 extension (series code `REC-024` from the round-1 numbering prefix,
  description, category, pause / inactive / archive reason + timestamps + actor, assignment type / team / members /
  rotation index / fallback, custom rule). Rows without meta still display (fallback code `RC-xxxxxx`).
* Route collisions: round-1 routes keep their paths; every new path uses a distinct literal segment (`series`,
  `calendar`, `frequency-view`, `executions`, ...). There is no `/recurring/{id}` route; a test asserts no
  (method, path) overlap with `work_screens`. Package `recurring` sorts before `work_screens`, so a parameter route
  would have shadowed `/recurring/summary`.
* Writes on a series check `office.recurring.manage` on the series' workspace (the engine key); engine calls
  (`OfficeOperationsService.update_recurring / generate_occurrence / create_recurring`) run in their own transaction,
  the module's own work is done in separate short transactions around them (never nested).
* Run now (`POST /recurring/series/{id}/run`) is the orchestration point: active exception covering the run date ->
  SKIPPED log + next run advanced past the window; dependencies evaluated (previous run completed / prerequisite task
  are automatic, the rest manual) -> BLOCKED log + 409 + DEPENDENCY_BLOCKED escalations; rotation / workload /
  fallback assignee resolved; engine generation timed; success -> execution log, active checklist copied into the
  generated record's description, custom calendar rules recompute `next_run_at`; failure -> FAILED log with error type,
  retry plan (1, 2, 3 days then MAX_REACHED), owner notification and FAILED_EXECUTION escalations. Every action writes
  `recurring_audit_log`.
* Execution history = execution logs UNION engine occurrences that have no log row (runs made from the round-1
  "Run now" or the office router still show, as SYSTEM runs without duration).
* Custom schedules: interval rules (every N days / weeks / months) map to engine fields; calendar rules
  (last working day, nth weekday, specific MM-DD dates, quarter-end + N days, day N + last working day) keep a monthly
  engine placeholder and `next_run_at` is recomputed by `validators.next_custom_date` after every run. The workweek
  comes from an ACTIVE `WORKWEEK` settings rule (workspace-specific first, e.g. `Sun-Thu`), default Mon-Fri.
* Frequency buckets: a custom rule always buckets as CUSTOM; MONTHLY interval 3/6/12 = Quarterly / Half-yearly / Yearly.
  "Overdue" = a due run that did not execute (see Fixes: the scheduler runs due slots every minute).
* Notifications: every reminder / escalation / failure notice goes through `work_automation.delivery.deliver()`
  (in-app now, Email / SMS / WhatsApp queued; unconfigured channels are skipped, see Fixes).

## Screens

| Mock | Where (module key / route) | Backed by |
|---|---|---|
| 23.00 Overview | `main` (round 1, unchanged) | `GET /recurring/summary`, `/recurring/items` (work_screens) |
| 23.01 All Recurring (filters, owner, bulk run / pause / resume / reactivate / deactivate, export) | `all-recurring` (rebuilt) | `GET /recurring/series`, `POST /recurring/series/bulk` |
| 23.02 By Workspace (KPI per workspace, grouped tables) | `by-workspace` (rebuilt) | `GET /recurring/series/groups?by=workspace` |
| 23.03 By Frequency (grouped tables, distribution, upcoming) | `by-frequency` (rebuilt) | `GET /recurring/series/groups?by=bucket` |
| 23.04 Upcoming (7/14/30, overdue list) | `upcoming` (rebuilt) | `GET /recurring/series?upcoming_days=` , `?status=OVERDUE` |
| 23.05 Templates | `templates` (round 1, unchanged) | `/recurring/templates` CRUD |
| 23.06 Recurring Details | `details/<id>` (hidden) | `GET /recurring/series/{id}`, all series actions |
| 23.07 Schedule / Calendar (month / week / day / list, filters, legend) | `calendar` | `GET /recurring/calendar?month=`, `GET /recurring/series?upcoming_days=7` |
| 23.08 - 23.12 Daily / Weekly / Monthly / Quarterly / Yearly | `daily`, `weekly`, `monthly`, `quarterly`, `yearly` | `GET /recurring/frequency-view/{bucket}` |
| 23.13 Custom Schedule (rule types, mix, rule guide, create) | `custom-schedule` | `GET /recurring/frequency-view/CUSTOM`, `POST /recurring/series/custom`, `PUT /recurring/series/{id}/schedule` |
| 23.14 Generated Work | `generated-work` | `GET /recurring/generated` |
| 23.15 Execution History | `execution-history` | `GET /recurring/executions` |
| 23.16 Failed Executions (retry / retry selected / resolve) | `failed-executions` | `GET /recurring/failures`, `POST /recurring/executions/{id}/retry|resolve`, `POST /recurring/failures/retry` |
| 23.17 Paused (reason, since, resume date, resume) | `paused` | `GET /recurring/lifecycle/paused`, `POST /recurring/series/{id}/pause|resume` |
| 23.18 Inactive (reason groups, reactivate) | `inactive` | `GET /recurring/lifecycle/inactive`, `POST .../deactivate|reactivate` |
| 23.19 Assignments (single / team / rotation / fallback) | `assignments` | `GET /recurring/assignments`, `PUT /recurring/series/{id}/assignment` |
| 23.20 Checklists (assign to series, auto-copy) | `checklists` | `/recurring/checklists` CRUD, `POST .../{id}/assign`, `GET /recurring/insights/checklists` |
| 23.21 Dependencies (check now, run gating) | `dependencies` | `/recurring/dependencies` CRUD, `POST .../{id}/check`, `GET /recurring/insights/dependencies` |
| 23.22 Linked Work | `linked-work` | `/recurring/links` CRUD, `GET /recurring/insights/links` |
| 23.23 Reminders & Notifications (test notification) | `reminders` | `/recurring/reminder-rules` CRUD, `POST .../{id}/test`, `GET /recurring/insights/reminders` |
| 23.24 Escalations (test escalation, auto-trigger on failure / block) | `escalations` | `/recurring/escalation-rules` CRUD, `POST .../{id}/test`, `GET /recurring/insights/escalations` |
| 23.25 Exceptions (apply to next run, run-time skip) | `exceptions` | `/recurring/exceptions` CRUD, `POST .../{id}/apply`, `GET /recurring/insights/exceptions` |
| 23.26 Logs / Audit History (add log note) | `logs-audit` | `GET /recurring/audit-log`, `POST /recurring/audit-log/notes`, `GET /recurring/insights/audit` |
| 23.27 Reports | `reports` | `GET /recurring/reports?days=` |
| 23.28 Archive (archive type, closure status, restore / reactivate) | `archive` | `GET /recurring/lifecycle/archive`, `POST .../archive|restore|reactivate` |
| 23.29 Settings (rules register + organization defaults drawer) | `settings` (replaces the round-1 form, which moved into the "Edit Defaults" drawer) | `/recurring/setting-rules` CRUD, `GET /recurring/insights/settings`, `GET|PUT /recurring/settings` |

Every series table shares one row menu (view details, edit, edit schedule, assignment, run now, pause, resume,
deactivate, reactivate, archive, restore, duplicate) and CSV export of the filtered rows.

## Endpoints added (all under `/api/v1`, organization scope)

Series: `GET /recurring/series`, `GET /recurring/series/options`, `POST /recurring/series/bulk`,
`POST /recurring/series/custom`, `GET /recurring/series/{id}`, `PATCH .../{id}/meta`, `PUT .../{id}/assignment`,
`PUT .../{id}/schedule`, `POST .../{id}/run|pause|resume|deactivate|reactivate|archive|restore|duplicate`.
Views: `GET /recurring/frequency-view/{DAILY|WEEKLY|MONTHLY|QUARTERLY|HALF_YEARLY|YEARLY|CUSTOM}`,
`GET /recurring/calendar`, `GET /recurring/generated`, `GET /recurring/executions`, `GET /recurring/failures`,
`POST /recurring/failures/retry`, `POST /recurring/executions/{id}/retry|resolve`, `GET /recurring/lifecycle/{paused|
inactive|archive}`, `GET /recurring/assignments`, `GET /recurring/reports`, `GET /recurring/insights/{kind}`,
`GET /recurring/audit-log`, `POST /recurring/audit-log/notes`.
CRUD (list / create / stats / get / patch / delete / restore): `/recurring/checklists`, `/recurring/dependencies`,
`/recurring/links`, `/recurring/reminder-rules`, `/recurring/escalation-rules`, `/recurring/exceptions`,
`/recurring/setting-rules`; actions `POST /recurring/checklists/{id}/assign`, `/recurring/dependencies/{id}/check`,
`/recurring/reminder-rules/{id}/test`, `/recurring/escalation-rules/{id}/test`, `/recurring/exceptions/{id}/apply`.

Permissions: reads and series views use the existing `office.recurring.read` (organization); series writes use the
existing workspace-level `office.recurring.manage`. New keys (read/create/update/delete/manage, registered in the
migration for the default organization / workspace roles): `office.recurring_checklist.*`,
`office.recurring_dependency.*`, `office.recurring_link.*`, `office.recurring_reminder.*`,
`office.recurring_escalation.*`, `office.recurring_exception.*`, `office.recurring_audit.*` (notes need `.create`),
`office.recurring_setting_rule.*`.

## Tables (migration `recurring_0001`)

`recurring_series_meta`, `recurring_execution_logs`, `recurring_checklists`, `recurring_dependencies`,
`recurring_links`, `recurring_reminder_rules`, `recurring_escalation_rules`, `recurring_exceptions`,
`recurring_audit_log`, `recurring_setting_rules` (all `screen_table(..., scope="organization")`: organization_id +
RLS policy, workspace FK, soft delete, audit columns, indexes).

## Fixes (2026-10-16)

Migration `20261016_recurring_fixes.py` (`recurring_fix_0001`, down_revision `work_automation_0001`): columns
`recurring_series_meta.item_type / event_duration_minutes`, `recurring_dependencies.ref_record_type / ref_record_id /
signaled_at`, tables `recurring_counters` (per-organization number sequences) and `recurring_dispatches` (one row per
delivered reminder / escalation, unique `(organization_id, dedupe_key)`), index `ix_recurring_exec_slot`.

* **Scheduler** (`recurring/automation.py` -> `runs.py`). `recurring.scheduler` (every 60 s) locks every due ACTIVE
  series (`next_run_at <= now`, `FOR UPDATE ... SKIP LOCKED`) and runs it through `runs.run_slot`, the same code
  `POST /recurring/series/{id}/run` uses: exceptions, holidays, dependencies, rotation / workload / fallback,
  generation in a SAVEPOINT, checklist copy, execution log, audit (`source=SCHEDULED`, no fake user), next-run
  recompute. Idempotent: an occurrence already GENERATED for the slot is returned instead of generating again
  (occurrences are unique per slot); a BLOCKED slot keeps one log row that is refreshed each cycle. Missed-run policy
  (series `missed_run_policy`, default from the Settings drawer): RUN_LATEST skips older slots (one SKIPPED log +
  MISSED_RUN escalation) and runs the latest, CATCH_UP runs every slot (25 per cycle), SKIP also skips a latest slot
  older than 24 h. Planned retries (`retry_status=SCHEDULED`, `next_retry_at <= now`) run automatically (also for
  slots that are no longer current); a failure marked resolved is re-run; exhausted retries stay overdue. Paused
  series auto-resume on their `resume_on` date. "Overdue" (status filter, KPIs, reports) = ACTIVE with
  `next_run_at` more than 10 minutes in the past, i.e. a due run that did not execute.
* **Reminders & escalations** (`recurring.notifications`, every 5 min, plus inline from runs): PRE_RUN rules |offset|
  days before the next run, DUE rules when the run generates its item, MISSED_RUN rules for overdue slots
  (after the offset), COMPLETION rules when a generated item is completed, ESCALATION rules for items still open
  offset days after due. Escalation rules: FAILED_EXECUTION and DEPENDENCY_BLOCKED from the run, MISSED_RUN /
  OVERDUE_COMPLETION / APPROVAL_PENDING from the cycle after `condition_days`. Everything goes through `deliver()`
  on the rule's channel(s), claimed once in `recurring_dispatches`, audited as NOTIFICATION / ESCALATION, and updates
  `last_sent_at` / `last_triggered_at`. Settings drawer: `notify_before_hours` sends the owner an "upcoming run"
  notice, `notify_on_failure` gates the owner failure notice, `skip_holidays` + ACTIVE `HOLIDAY` setting rules
  (`2026-12-25`, ranges `2026-10-02..2026-10-04`, yearly `01-26`) skip runs, numbering honours an ACTIVE `NUMBERING`
  rule (`SER-####`) else `numbering_prefix`. Recipients: the rule's user, else "team / members" -> series team +
  owner, else the owner (fallback, creator). Test buttons deliver on the rule's channels too.
  `GET /recurring/notification-channels` shows which channels are configured (panel on Reminders and Escalations).
* **Round-1 Run now**: `POST /recurring/items/{id}/generate` delegates to `recurring.service.run_series` (same logic,
  same logs) and the round-1 table button calls `POST /recurring/series/{id}/run`.
* **Round-1 frequency chart / list**: `GET /recurring/summary` groups by `frequency_bucket` (custom rules are
  CUSTOM); `/recurring/items` labels and filters with the round-2 buckets.
* **Dependencies**: every type is evaluated from real records (`runs.evaluate_dependency`): document (active with a
  file; without a reference, a document linked to the series since its previous run), approval (APPROVED / REJECTED,
  or the latest approval raised on the series), data available (referenced record exists), linked record ready
  (referenced record, or all linked tasks / jobs / tickets / projects, completed), external trigger
  (`POST /recurring/dependencies/{id}/signal` since the previous run), previous run, prerequisite task. A dependency
  with nothing to check is NOT_CONFIGURED (does not block). Statuses are no longer typed in; they are evaluated on
  create, on "Check now", before each run and every notification cycle.
* **Generated Work 23.14**: series can generate `REMINDER` (a `task_reminders` row of type RECURRING on a carrier task,
  delivered by the Tasks `tasks.reminders` handler, listed on Tasks > Reminders) and `EVENT` (`office_meetings` with
  attendees, shown by the global Calendar / Today providers) via `recurring_series_meta.item_type` (round-1 create
  drawer, custom-schedule create, Edit series). KPI "Reminders / Events", type filter, trend and donut include them.
* **Custom calendar rules**: `run_slot` computes the next run with the series' own rule; the scheduler realigns any
  `next_run_at` an engine path moved by the monthly placeholder (office router generate, round-1 edits), respecting
  applied MOVE / RUN_ON exceptions.
* **No client caps**: By Workspace / By Frequency use `GET /recurring/series/groups?by=workspace|bucket` (SQL GROUP BY
  over a subquery + `row_number()` top rows per group, workspace groups paginated); series options and insight boards
  have no row cap (board series lookups are id-scoped); the calendar projects every live series.
* **Numbers**: series codes and run numbers come from `recurring_counters` (`INSERT .. ON CONFLICT DO UPDATE SET value =
  GREATEST(value, highest in use) + 1 RETURNING`), never `count + 1` / `max + 1`.

* **Dependency history**: `recurring_dependency_checks` keeps one row per evaluation that changed a dependency's
  status (source CHECK / RUN / CYCLE / SIGNAL, previous and new status) plus every external-trigger signal; the
  "Dependency Check Trend" counts these rows per day (SQL GROUP BY over the last 30 days).
* **Event lead time**: `recurring_series_meta.event_lead_days` ("Create events N days ahead", Edit series / round-1
  create drawer / custom create, default 0 = at the slot). The scheduler treats an EVENT series as due when its next
  run is within the lead window and generates every slot up to now + N days in order (25 per cycle); each slot is
  generated once (occurrence unique per slot), the next run then moves past the window.

## Known gaps

* Migration not applied here (coordinator merges heads and upgrades). Tests use fake sessions plus SQL compiled for
  PostgreSQL; the scheduler, notification cycle and request paths were also exercised once against the local database
  inside a rolled-back transaction.

## Visual fidelity pass (2026-10-22)

The recurring screens were compared with the 23.xx mock PNGs and restyled. No API, mutation, permission or route changed.

* **Area visual layer** `frontend/web/src/domains/work/recurring/vis.tsx` + `vis.css` (prefix `fx-`, shared with Approvals):
  icon title cells (icon shows what the series generates: task / job / ticket / reminder / event), workspace chips,
  initials avatars, "24 / OCT" date blocks, icon quick-action tiles, a donut with an "n (pct%)" legend, an area trend
  chart, the purple "Set it once" promo card, icon fact grids, mini stat tiles, a tip card and tinted group cards.
  Drop-in `QuickActions`, `Donut` and `LineChart` replace the plain `../shared` versions on every recurring screen.
* Every recurring page root carries `fx-page` (24px side gutter, compact tables, single-line cells, pill statuses,
  `...` icon row menus). Templates (a kit `ResourcePage`) is wrapped in `fx-rp` for the same gutter.
* Overview (23.00): KPI tiles with icons and the executions delta, compact table, donut by frequency, area execution
  trend, date-block upcoming list, 6 icon quick actions, promo card. All Recurring (23.01) and every `SeriesTable`
  register: icon title linking to `/recurring/details/<id>`, workspace chip, avatar owner, last-run check/cross icon.
  Details (23.06): rebuilt as the mock (hero, icon fact grid, boxed schedule grid, linked records with type icons,
  reminders list, status timeline, big next/last-run date boxes, icon execution summary, quick tiles, tips card).
  By Workspace / By Frequency (23.02/23.03): tinted group cards with icon, count badge and View All.
* Left out (no data): template "Most used" counts, per-template assignee/reminders, Calendar legend by workspace.
  The demo seed has only Office-workspace series and no daily/weekly-yearly/custom, failed, paused-with-reason or
  reminder data, so many sub-screens render their empty states.
