# Reports As Built

Status: As-built (SPEC-033, 2026-10-08)

## Purpose and Source of Truth

The Reports section (`/reports`) is an organization-level reporting workspace over the Office work entities (projects, service tickets, jobs, tasks, approvals, recurring definitions). It provides an overview dashboard, a saved-report library, scheduled report definitions, an ad-hoc report builder, an export history with downloadable files, and per-organization report settings.

| Concern | Code |
|---|---|
| Backend package | `backend/app/modules/reports_screens/` (`models.py`, `router.py`, `schemas.py`, `service.py`, `engine.py`, `renderers.py`, `schedule.py`, `constants.py`) |
| Migration | `backend/migrations/versions/20261008_reports_screens.py` (`reports_0001`, down_revision `20260927_0030`; 4 tables, permission keys) |
| Frontend | `frontend/web/src/domains/reports/` (`index.ts`, `OverviewPage`, `SavedPage`, `ScheduledPage`, `BuilderPage`, `ExportsPage`, `SettingsPage`, `AnalyticsPage`, `api.ts`, `common.tsx`) |
| Section tabs (defaults) | `frontend/web/src/domains/sections.ts` (`reports`) |
| Tests | `backend/tests/test_reports_screens.py` |
| Audit doc | none: `docs/mockscreen-wiring/` has no `reports.md`; `COVERAGE.md` counts the 25.xx screens done on the strength of the registration |

Report data comes from the engine's registry (`engine.SOURCES`) of Office entities; saved reports, schedules, export records and settings are the only new persisted entities.

## Scope Model (organization vs workspace)

Organization scoped. Routes use `organization_scope_ref` (active organization from `X-Organization-ID`, else the caller's primary organization) and prefix `/api/v1/reports`. All four tables use `OrganizationScreenMixin` (`organization_id NOT NULL`, `workspace_id NULL`). `workspace_id` on a saved report, schedule or export is an optional scope link, validated to belong to the organization (`ensure_workspace_in_organization`). Report data is read by joining each source table to `workspaces` and restricting to `workspaces.organization_id = active organization`; there is no per-workspace permission filter on report rows (authorization is organization level only).

## Screens and Routes

Registered in `domains/reports/index.ts` for section key `reports`. URL shape `/reports/<tab>/<recordId?>`.

| Route | Tab key | Label | What it shows |
|---|---|---|---|
| `/reports/overview` | overview | Overview | Filters: date range (default month-to-date), workspace, module, user. KPI cards: total items tracked (with change versus the previous period of equal length), completed, in progress, overdue, active users. Charts: work overview time series (created, completed, in progress, overdue per day), items by type donut, items by workspace bars. Recent Reports (last 7 export records with download), scheduled (next 3 active schedules), Quick Reports (8 shortcuts) and an Export menu (PDF, Excel, CSV) that generates a summary export |
| `/reports/saved` | saved | Saved Reports | KPIs (total, favorites, shared, recently viewed in 30 days, new this month), search, owner/category/visibility filters, sort (Last Viewed, Newest Saved, Name, Recently Updated), library table (paged 10), row actions: Open in Builder, Edit details, Duplicate, Favorite toggle, Delete; create-details drawer |
| `/reports/scheduled` | scheduled | Scheduled Reports | KPIs (total, daily, weekly, monthly), summary (active recipients, paused, new this month), UI filters (search, workspace, module, status, run date window; the API also filters by frequency), table (name, frequency, recipients, format, next run, last run, status), schedule drawer (name, saved report, module, frequency, day, time in UTC, recipients, format, status, workspace, tags); row actions: edit, Run now, Pause/Activate, duplicate, delete |
| `/reports/builder` | builder | Report Builder | Module picker, date range, workspace; field list per module; Filters, Grouping (max 2), Sorting (max 3), Calculations; visualization (bar, line, pie, table, kpi); live preview (chart or table); Save (creates or updates a saved report; `recordId` opens an existing one), Export (PDF, Excel, CSV, JSON), Save as Template (a saved report tagged `template`) |
| `/reports/exports` | exports | Export History | KPIs (total, successful, processing, failed), search, format/status/user/workspace filters and date range, sort (Newest, Oldest, Name, Largest), table with download, Regenerate (retry) and Delete |
| `/reports/settings` | settings | Settings | Six sections: Default Formats, Timezone, Date Ranges, Permissions, Sharing Settings, Export Settings; KPI summary; Save and Reset to defaults |
| `/reports/analytics` | analytics (hidden, no tab) | Workspace Analytics | wraps `modules/reporting-analytics/ReportingAnalyticsPage` for the selected workspace (the pre-existing workspace-level reporting module); not part of `reports_screens` |

Sidebar placement: WORK group, path `/reports` (see `11-shell-and-global-productivity.md`).

## Entities

| Table (model) | Key columns | Enums and constraints |
|---|---|---|
| `report_saved_reports` (`ReportSavedReport`) | name, description, category (default SUMMARY), visibility (default PRIVATE), is_favorite, owner_user_id, owner_name, created_by_name, tags (JSONB, max 20, 40 chars each), config (JSONB `ReportConfig`), last_viewed_at, view_count | category SUMMARY, SERVICE_TICKETS, PROJECTS, TASKS, JOBS, APPROVALS, RECURRING, USERS, WORKSPACE, FINANCE, LEGAL, OTHER; visibility PRIVATE, TEAM, SHARED; indexes (organization_id, visibility), (organization_id, owner_user_id) |
| `report_schedules_v2` (`ReportSchedule`) | name, description, saved_report_id (FK SET NULL), module (default `summary`), modules (JSONB), frequency, delivery_day, delivery_time `HH:MM`, recipients (JSONB, max 200), format, status, tags, last_run_at, run_count; computed properties `next_run_at` (null unless ACTIVE), `recipient_count` | frequency DAILY/WEEKLY/MONTHLY; status ACTIVE/PAUSED/DRAFT; format PDF/EXCEL/CSV/EMAIL_SUMMARY; WEEKLY needs `delivery_day` a weekday name, MONTHLY needs 1-31 (schema validators); index (organization_id, status) |
| `report_export_records` (`ReportExportRecord`) | name, report_type, module, format, status, file_name, file_size_bytes, row_count, generated_by_name, saved_report_id, schedule_id (FKs SET NULL), params (JSONB: config, sample), error_message, completed_at, content (deferred `LargeBinary`) | format PDF/EXCEL/CSV/JSON; status PROCESSING/COMPLETED/FAILED; indexes (organization_id, status), (organization_id, created_at) |
| `report_settings` (`ReportSettings`) | default_format PDF, secondary_format EXCEL, page_size A4, orientation PORTRAIT, include_charts/filters/branding true, decimal_precision 2 (0-6), filename_pattern `{report_name}_{date}`, timezone Asia/Kolkata, default_date_range THIS_MONTH, sharing_default WORKSPACE_TEAMS, allow_member_create/export true, export_profile STANDARD, max_export_rows 50000 (100-1,000,000), export_retention_days 90 (1-3650) | one row per organization (unique index `uq_report_settings_org`); filename pattern placeholders limited to `{report_name}`, `{date}`, `{workspace}`; page size A4/LETTER/LEGAL; orientation PORTRAIT/LANDSCAPE; date ranges TODAY, THIS_WEEK, THIS_MONTH, LAST_MONTH, THIS_QUARTER, THIS_YEAR, LAST_30_DAYS; sharing PRIVATE/WORKSPACE_TEAMS/ORGANIZATION; profile STANDARD/EXTENDED/LIGHT |

`ReportConfig` (stored in `config`): `module`, `workspace_id`, `date_from`, `date_to` (to not before from), `filters` (max 20, each `{field, value|list}`), `group_by` (max 2), `sort` (max 3, asc/desc), `columns` (max 40), `calculations` (max 10), `visualization` (bar, line, pie, table, kpi). Unknown properties inside filters and sorts are rejected.

### Report sources (engine)

| Module key | Entity | Owner column | Completed statuses | In-progress statuses | Overdue basis |
|---|---|---|---|---|---|
| projects | `office_projects` | owner_user_id | COMPLETED | ACTIVE | end_date (date) |
| tickets | `office_service_tickets` | assigned_to_user_id | RESOLVED, CLOSED | TRIAGED, IN_PROGRESS, WAITING | due_at |
| jobs | `office_jobs` | assigned_to_user_id | COMPLETED | READY, IN_PROGRESS, BLOCKED | due_at |
| tasks | `office_tasks` | assigned_to_user_id | DONE | IN_PROGRESS, BLOCKED | due_at |
| approvals | `office_approval_requests` | requested_by_user_id | APPROVED | PENDING | none |
| recurring | `office_recurring_definitions` | assigned_to_user_id | none | ACTIVE | none |
| summary (computed) | per-module totals | n/a | n/a | n/a | n/a |
| users (computed) | per-person totals across sources | n/a | n/a | n/a | n/a |

Each source defines its selectable fields (key, label, kind text/enum/date/number, default column, groupable). Enum and text fields are filterable; only fields marked groupable can be grouped. Overdue means due before now (or today), with a non-null due value and a status outside completed and closed sets.

## API Endpoints

Prefix `/api/v1/reports`. Permission keys are `report.<resource>.<action>`; the migration registers read, create, update, delete, manage for `overview, builder, saved_report, schedule, export, settings`. Reads use `.read`; writes use `.manage`. Default grants (from `register_permissions`): workspace_admin, workspace_manager and organization_admin get every key; workspace_member and organization_member get `.read` keys only.

| Method and path | Behaviour | Key |
|---|---|---|
| `GET /overview` | `date_from`, `date_to` (default month start to today, max 366 days, 422 otherwise), `workspace_id`, `module`, `user_id`; returns KPIs, timeseries, by_type, by_workspace, plus `recent_reports` (7) and `scheduled` (3 soonest) | `report.overview.read` |
| `GET /quick-reports` | fixed list of 8 shortcuts (work summary, tasks, tickets, jobs, approvals, recurring, user activity, projects) | `report.overview.read` |
| `GET /filter-options` | workspaces of the organization, users that own or are assigned work, module list | `report.overview.read` |
| `GET /builder/sources` | module/field metadata and calculation catalog (`total_count`, `completed_count`, `overdue_count`, `completion_rate`) | `report.builder.read` |
| `POST /builder/preview` | runs a `ReportConfig` (`limit` default 25, max 200; `offset`); returns columns, rows, total, groups, calculations | `report.builder.read` |
| `GET /saved-reports` | filters `q`, `owner`, `category`, `visibility`, `favorite`; sort `last_viewed_at` (default desc), `created_at`, `updated_at`, `name`; private reports are visible only to owner or creator | `report.saved_report.read` |
| `GET /saved-reports/summary` | totals, favorites, shared, recently viewed (30 days), new this month, owner names, last 5 viewed | `.read` |
| `POST /saved-reports` | owner = caller; module in config must exist (422 `REPORT_MODULE_UNKNOWN`) | `.manage` |
| `GET/PATCH/DELETE /saved-reports/{id}` | PATCH/DELETE only by owner or creator (403 `REPORT_NOT_OWNER`); PATCH honours `version` (409); DELETE is soft | read / `.manage` |
| `POST /saved-reports/{id}/favorite` (body `{value}`), `/view` (stamps last viewed, +1 view count), `/duplicate` (copy named "<name> (Copy)", PRIVATE, not favorite) | | read, read, `.manage` |
| `GET /schedules`, `GET /schedules/summary` | list filters `q, frequency, status, module, linked_workspace_id, date_from/to` (window matches next or last run), sort `next_run` (default), `name`, `last_run`; summary counts by frequency, active recipients, paused, new this month, next 5 | `report.schedule.read` |
| `POST /schedules`, `GET/PATCH/DELETE /schedules/{id}`, `POST /schedules/{id}/restore` | from the CRUD kit; create validates module and any saved-report link | `report.schedule.read/manage` |
| `POST /schedules/{id}/pause`, `/resume` | status PAUSED / ACTIVE, audit event | `.manage` |
| `POST /schedules/{id}/run` | generates the export immediately (saved report config if linked; `EMAIL_SUMMARY` renders as PDF), stamps `last_run_at`, `run_count`+1 | `.manage` |
| `GET /exports`, `GET /exports/summary`, `GET /exports/{id}` | filters `q, format, status, user, linked_workspace_id, date_from/to`; sort `created_at`, `name`, `file_size_bytes` | `report.export.read` |
| `POST /exports/generate` | body `{name, format?, config | saved_report_id, sample?}`; format defaults to settings default; builds, renders and stores the file synchronously | `report.export.manage` |
| `GET /exports/{id}/download` | 409 `EXPORT_NOT_READY` unless COMPLETED; 410 `EXPORT_CONTENT_MISSING` if content was removed; returns the file with its media type and `Content-Disposition` | `.read` |
| `POST /exports/{id}/retry`, `DELETE /exports/{id}` | retry only for non-COMPLETED (409 `EXPORT_ALREADY_COMPLETED`); delete soft-deletes and nulls `content` | `.manage` |
| `GET /settings`, `PUT /settings`, `POST /settings/reset` | defaults returned with `persisted=false` when no row exists; PUT creates or updates (409 on `version` mismatch); reset deletes the row | `report.settings.read/manage` |

Create, update, delete, favorite, duplicate, pause/resume, generate, retry and settings changes write `report.<resource>.<action>` audit events.

## Business Rules

| Rule | Detail |
|---|---|
| Date basis | report rows are selected by `created_at` within the range (not by due or completion date); the overview default range is the current month to today and is capped at 366 days |
| Previous-period comparison | previous range has the same length immediately before the start; `total_change_pct` is null when the previous total is 0 |
| KPI percentages | completed, in-progress and overdue percent of total, rounded; `active_users` = distinct owners/assignees in range |
| Completed series | counted by the source's completion column (or `updated_at` if none) within the range |
| Export generation | synchronous: row limit is `max_export_rows` (10 rows when `sample=true`); renders CSV, JSON, XLSX (hand-built zip), PDF (plain text layout, honours page size, orientation, precision); any failure is recorded as a FAILED export with `error_message` instead of an error response |
| File name | settings `filename_pattern` with `{report_name}`, `{date}` (UTC) and `{workspace}` (always `all`), sanitized to `[A-Za-z0-9._-]`, max 120 characters, extension by format |
| Settings consumed by exports | `default_format`, `page_size`, `orientation`, `include_filters` (filter lines in the PDF header), `decimal_precision`, `filename_pattern`, `max_export_rows` |
| Schedule next run | `compute_next_run` returns the first UTC occurrence after now: daily at HH:MM, weekly on the weekday, monthly on day N (clamped to month length); only ACTIVE schedules have a next run |
| Saved report visibility | PRIVATE visible to owner or creator; TEAM and SHARED are visible to every user with `report.saved_report.read` in the organization |

## Known Gaps and Partial Areas

| Area | Status (verified in code) |
|---|---|
| Schedule execution | no scheduler or worker: schedules never run on their own; `next_run_at` is computed for display and only "Run now" produces an export |
| Delivery | `recipients` and `EMAIL_SUMMARY` are stored; nothing is emailed |
| Settings stored but not enforced | `secondary_format`, `include_charts`, `include_branding`, `timezone` (schedule times are UTC), `default_date_range` (UI preset only), `sharing_default`, `allow_member_create`, `allow_member_export`, `export_profile`, `export_retention_days` (no purge job) are persisted and edited but no code reads them |
| Visibility TEAM | behaves like SHARED; there is no team membership check |
| Data coverage | sources are Office entities only; categories FINANCE and LEGAL exist as labels but have no source; no timesheet, client, document or SLA sources |
| Workspace permissions | row-level visibility follows organization membership, not the caller's workspace roles |
| Exports storage | file bytes are stored in the database row (`content`), not in file storage |
| Charts in PDF/Excel | exports are tabular only |
| Analytics tab | the hidden `analytics` route delegates to the older workspace reporting module, which is separate from this package |

## Deviations From Earlier Specs

| Earlier spec | Software does instead |
|---|---|
| `spec/18-reporting-analytics-insights/02-report-definition-model.md`, `03-metrics-registry.md`, `04-dimensions-and-grouping.md` (metric registry, dimensions, aggregations) | hard-coded engine sources with fixed field lists, two group-by levels and four calculations; no metric registry, no dimension catalog |
| `spec/18-reporting-analytics-insights/07-dashboard-model.md`, `08-widget-model.md` | no dashboard or widget entities; the Overview is a fixed layout |
| `spec/18-reporting-analytics-insights/10-saved-reports.md` | saved reports store the builder config with PRIVATE/TEAM/SHARED visibility and owner-only edit; no sharing grants, versions or sensitive-data classification |
| `spec/18-reporting-analytics-insights/11-scheduled-reports.md` | schedules are definitions with a computed next run and manual run; no scheduler, retries, delivery receipts or timezone-aware schedules |
| `spec/18-reporting-analytics-insights/12-export-model.md` | exports are synchronous and stored in the database; statuses PROCESSING/COMPLETED/FAILED; no async queue, expiry, or watermarking; retention setting is not enforced |
| `spec/18-reporting-analytics-insights/14-snapshots-and-history.md`, `13-reporting-projections.md`, `23-data-freshness.md` | reports query live Office tables; no projections or snapshots |
| `spec/18-reporting-analytics-insights/20-report-permissions.md`, `19-sensitive-data-reporting.md` | six permission resources (`report.overview/builder/saved_report/schedule/export/settings`), org-level only; no per-metric or sensitivity rules |
| `spec/18-reporting-analytics-insights/16-cross-workspace-reporting.md` | all reports are cross-workspace by default within the organization, optionally narrowed to one workspace |
| `spec/05-office/advanced/08-reports.md` (workspace-owned report definitions) | no workspace-owned report definitions; the Office workspace has no Reports page beyond the legacy quick view (see `08-office-tabs.md`) |
