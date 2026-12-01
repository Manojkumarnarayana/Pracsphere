# Practice Work API (templates, timesheets, budgets, capacity, period jobs)

Purpose: the person routes behind the Jobs tabs Template Library, My Timesheet, Timesheet Approvals, Capacity and Budget vs Actual.
Audience: developers, integrators.
Related: `docs/database/92-practice-work.md`, `docs/api/92-engagement-jobs-api.md`, `backend/app/modules/practice_work/`, repo-root `PLATFORM-CONTRACTS.md` contract 10 and "Staff availability feed and time billing (P2-05)".
Last reviewed: 2026-11-04 (gap1 P2-05).

## Implementation status

Built 2026-11-04 on branch `gap1/p2-05` (migration `p205_practice_work_0001`). Not deployed. Tests: `backend/tests/test_gap1_p2_05_practice_work.py` (throwaway PostgreSQL, runtime role).

All routes are under `/api/v1/practice-work`, organization scope (active organization), person sign-in. Every read and write checks its permission inside the transaction (RLS GUC) and every job read goes through the P0-03 visibility rule: private and legal-confidential work stays hidden from people who cannot open it. Errors are problem details (`code`, `title`, `detail`).

## Permissions

| Key | Who (default grants) | Used by |
|---|---|---|
| `office.job_template.read` / `.manage` | members read; organization admins manage | template library |
| `office.job.manage` | members | applying a template to a job, period jobs |
| `office.job_time.manage` | members | logging time, timer |
| `office.work_timesheet.read` / `.manage` (new) | members | own week, submit |
| `office.work_timesheet.approve` (new) | organization admins | approvals list and decisions |
| `office.work_capacity.read` (new) | organization admins | whole capacity board (others see their own row) |

## Template library (versioned)

| Method and path | Body / query | Answer |
|---|---|---|
| `GET /templates` | `include_retired` | `{items: [template]}` (no versions) |
| `POST /templates` | `{code, name, description?, service_code?, items: [item]}` | 201 template with draft v1; 409 `template_code_taken` |
| `GET /templates/{id}` | | template with `versions` (newest first) |
| `PATCH /templates/{id}` | `{name?, description?, service_code?, status?: ACTIVE\|RETIRED}` | template (header fields are not versioned) |
| `PUT /templates/{id}/draft` | `{items, change_note?}` | template; 409 `version_locked` when there is no draft |
| `POST /templates/{id}/draft` | | 201 new draft copied from the current version; 409 `draft_exists` |
| `POST /templates/{id}/publish` | `{change_note?}` | template; the draft becomes PUBLISHED and the previous version SUPERSEDED; 409 `no_draft`, 422 `empty_version` |
| `POST /jobs/{job_id}/apply-template/{template_id}` | | 201 `{job_id, template_code, version_no, items_added}`; 409 `template_already_applied`, `not_published`, `template_retired` |
| `GET /hub-services` | | PracHub service catalogue for the form: `{available, reason, items: [{code, name, owning_app, recurrence}]}` |

Item: `{key?, title, guidance?, default_role?, budget_minutes (0-100000), billing_basis: fixed|time|none, item_type: MANDATORY|OPTIONAL}`. Template: `{id, code, name, description, service_code, status, published_version, draft_version, item_count, budget_minutes, versions?}`.

Applying a version adds one checklist item per template item (any order; the guidance goes into the item's notes and is advice only) and records budget, role and billing basis. Engagement jobs (`POST /api/int/engagement-jobs`) use the published version of the ACTIVE template whose code is the service's `checklist_template_ref`, else whose `service_code` is the engagement service, before the older `jobs_templates` match.

## Time and weekly timesheets

| Method and path | Body / query | Answer |
|---|---|---|
| `POST /time` | `{job_id, checklist_item_id?, entry_date, minutes (1-1440), description?, billable}` | 201 entry; 422 `item_not_on_job`; 409 `timesheet_locked` (week submitted or approved) |
| `POST /timer/start` | `{job_id, checklist_item_id?, description?, billable}` | 201 running entry; 409 `timer_already_running` |
| `POST /timer/{entry_id}/stop` | | the stopped entry (jobs timer, only the person who started it) |
| `GET /timesheets/me` | `week` (any date in the week; default today) | `{sheet, entries, days[7], total_minutes, billable_minutes, can_submit, submit_lock_reasons, editable}` |
| `POST /timesheets/me/submit` | `week` | sheet SUBMITTED, entries PENDING; 409 `cannot_submit` with the reasons (already submitted/approved, timer running, no time) |
| `GET /timesheets` | `status` (default SUBMITTED) | approvers: `{items: [sheet + user_name, is_own]}` |
| `GET /timesheets/{id}` | | own sheet or approver: `{sheet, entries, hidden_entries, days, can_decide, decide_lock_reasons}` |
| `POST /timesheets/{id}/decision` | `{decision: approve|reject, note?}` | sheet; 403 `self_approval` (maker-checker), 409 `not_submitted`, 409 `jobs_not_visible`, 422 `note_required` (reject) |

Entry: `{id, entry_code, entry_date, minutes, billable, status (RUNNING|LOGGED|PENDING|APPROVED), description, started_at, job_id, job_reference, job_title, checklist_item_id, item_title}`. Time stays in `jobs_time_entries`, so the job's Time tab and `GET /jobs/{id}/time-summary` count it too.

**Lock (all paths).** A PENDING or APPROVED entry cannot be edited or deleted, an entry cannot be set to PENDING or APPROVED, and no time can be added to a submitted or approved week, through these routes, the Jobs CRUD (`/jobs/time-entries`) or the jobs timer: 409 `timesheet_locked` with the reason. A rejected week is editable again.

## Budget vs actual

| Method and path | Query | Answer |
|---|---|---|
| `GET /budget` | `only_warnings`, `include_closed` | `{jobs: [job figures + engagement_id, engagement_reference, service_code, period, billing_status], engagements: [figures + reference, jobs], warnings}` |
| `GET /jobs/{job_id}/budget` | | job figures + `items` (budget, actual, guidance, role, billing basis, done), `done`/`total`, `engagement`, `warnings` |
| `GET /engagements/{engagement_id}/budget` | | engagement figures + `jobs` (every period) |

Figures: `{budget_minutes, actual_minutes, variance_minutes, used_percent, status: no_budget|ok|near|over}` (near = 80-100 %, over = above 100 %). A job's budget is the sum of its template item budgets, else its estimate (`budget_source`); `job_status` is the job's display status; `unallocated_minutes` is time not logged on an item.

## Capacity board

`GET /capacity?start=<date>&weeks=1..12` (default 4): `{from, to, weeks, hours_per_day, scope: everyone|own, leave_source: prachrms|unavailable, leave_warning, rows: [{user_id, name, weeks: [{week_start, available_minutes, leave_minutes, load_minutes, utilisation_percent, status: ok|high|over|no_capacity}], unscheduled_minutes}]}`. Available = Monday-Friday x `PRACWORKOS_CAPACITY_HOURS_PER_DAY` less PracHRMS leave and holidays; load = remaining budget of open budgeted items (item assignee, else job assignee) in the week of the item's due date, else the job's (overdue work lands in the first week; none = unscheduled), plus estimates of assigned open jobs without budgeted items. When PracHRMS cannot answer, `leave_warning` says why and every row has `leave_source: unavailable`.

## Period jobs (recurring services)

| Method and path | Body | Answer |
|---|---|---|
| `GET /engagement-jobs/{job_id}/periods` | | `{engagement_reference, service_code, items: [job summary + period, billing, link_status, link_error]}` |
| `POST /engagement-jobs/{job_id}/periods` | `{period, due_date?}` | 201 new period job (200 when that period already has one): same engagement and service, same practice template, its own billing item; registered with PracHub as an engagement link (`link_status`) |
| `POST /engagement-jobs/{job_id}/register-link` | | registers the job with PracHub again (after a failure) |

Periods: `YYYY-MM`, `YYYY-YY-Qn`, `YYYY-YY-Hn`, `YYYY-YY` (contract 14); 422 otherwise. Any period in any order.

## Billing request additions (sender, see `92-engagement-jobs-api.md`)

For a job with practice-template items the billing request to PracFinance carries `period` (period jobs) and `work: {time_lines: [{item_ref, label, minutes}], include_fixed_fee, unapproved_minutes}`: approved billable time on `time` items, and whether a `fixed` item exists. While billable time on `time` items is not approved the request waits (`billing_error` "Waiting for timesheet approval: n h"), re-checked every pass. `Idempotency-Key` is `<engagement_id>:<service_code>[:<period>]`.
