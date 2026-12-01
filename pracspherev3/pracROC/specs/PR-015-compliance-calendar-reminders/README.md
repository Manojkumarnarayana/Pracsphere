# PR-015-compliance-calendar-reminders — README.md

## Overview

**PR-015 — Compliance Calendar & Reminders** is the scheduling and reminder layer that sits on top of the compliance items created by [PR-014](../PR-014-compliance-engine/README.md). The master plan assigns this batch "compliance calendar, today/week/month views, reminders, recurring reminders, escalation, notifications".

What exists is a storage and CRUD foundation. Three tenant-scoped tables (calendar events, reminder rules, reminder history), one router with seven routes, a month-grid compliance calendar and a read-only reminder-rule list are built. Nothing turns a compliance item into a calendar event, nothing evaluates a reminder rule and nothing sends a reminder: `backend/app/workers/reminder_tasks.py` and `backend/app/workers/celery_app.py` are comment-only placeholders, so there is no scheduler and no delivery. Calendar events and reminder-history rows exist only when a tenant owner or admin posts them through the API. Escalation has no table, column or route.

---

## Specification ID

```text
PR-015
```

Module code used in requirement IDs: `CAL`.

---

## Status

Status values: `Built` (present in the working tree), `Partial` (present but incomplete against this spec), `Planned` (not present).

| Area | Status | Evidence |
|---|---|---|
| Calendar event, reminder rule and reminder history models | Built | `backend/app/models/compliance_calendar_event.py`, `compliance_reminder_rule.py`, `compliance_reminder_history.py` |
| Migration | Built | `backend/migrations/versions/0015_compliance_calendar_reminders.py` |
| Pydantic schemas | Built | `backend/app/schemas/compliance_calendar.py` |
| Router (7 routes) registered under `/api/v1` | Built | `backend/app/api/v1/compliance_calendar.py`, `backend/app/api/router.py` |
| Tenant scoping of every query | Built | Every `select` in `compliance_calendar.py` filters on `tenant_id == context.tenant.id` |
| Mutations limited to tenant owner / admin / superuser | Built | Local `require_admin(context)` called by all three `POST` handlers and the `PATCH` handler |
| Validation that linked records belong to the tenant | Partial | `compliance_item_id` (event and history) and `entity_id` (event) are checked; `financial_year_id` and `reminder_rule_id` are stored as supplied |
| Upcoming / due-soon / overdue buckets | Partial | `bucket` query parameter on `GET /compliance/calendar`; the due-soon window is a hard-coded 7 days and there is no completed bucket |
| Today / week / month views | Planned | The API offers only `start_date` / `end_date`; the calendar page is a table with no view switch |
| Calendar events generated from compliance items | Planned | No code creates an event except `POST /compliance/calendar/events` |
| Event update, reschedule, complete, delete | Planned | No `PATCH` or `DELETE` route for events |
| Reminder scheduling and recurring reminders | Planned | `days_before_due`, `repeat_interval_days`, `stop_on_completion` are stored only; `backend/app/workers/reminder_tasks.py` is a placeholder |
| Reminder delivery (in-app, email, SMS, push) | Planned | No provider call anywhere; `channel` is free text |
| Escalation | Planned | No model, column or route |
| In-app notification of reminders | Planned | A per-user notification store exists outside this batch (`backend/app/models/notification.py`, router `backend/app/api/v1/notifications.py` registered in `router.py`, migration `0052_shell_notifications`, helper `create_notification` in `backend/app/services/notifications.py`), but no PR-015 code creates a notification |
| Audit of rule changes and reminder activity | Planned | No history table for rules or events; no audit write |
| Pagination on list routes | Planned | Lists return every matching row |
| Compliance Calendar screen | Built | `frontend/src/pages/compliance/ComplianceCalendarPage.tsx` — month grid of compliance-item due dates plus unlinked calendar events, day panel, filters, upcoming deadlines; no week view |
| Reminder Rules screen | Partial | `frontend/src/pages/compliance/ReminderRulesPage.tsx` — read-only table on the `Page` frame |
| Create / edit forms, reminder history screen | Planned | `frontend/src/api/complianceCalendar.ts` has two read functions only |
| Backend tests | Partial | `backend/tests/test_compliance_calendar_models.py` (3 model-construction tests) |
| Frontend tests | Planned | None for this module |

---

## Scope

- Calendar events per tenant, optionally linked to a compliance item, an entity and a financial year.
- Date-range queries and upcoming / due-soon / overdue / completed buckets.
- Today, week and month calendar views with a selected-date panel.
- Reminder rules: channel, offset before the due date, repeat interval, stop-on-completion, compliance-type and priority filters, active flag.
- Reminder history: one row per reminder attempt with channel, recipient, schedule time, send time, provider reference and error.
- A scheduler that evaluates active rules against open compliance items and queues reminders, including recurring reminders.
- Escalation when an item stays open past its due date or a reminder goes unacknowledged.
- In-app notification of reminders; hand-off to the communications module for external channels.
- Tenant-scoped APIs, Compliance Calendar and Reminder Rules screens, migration, tests and documentation.

---

## Out of Scope

- Compliance rules, applicability and due-date derivation — [PR-014](../PR-014-compliance-engine/README.md). This batch reads `compliance_items`; it does not compute statutory due dates.
- Tasks, assignments, maker-checker and SLA tracking — [PR-016](../PR-016-workflow-tasks/README.md).
- Email / SMS templates, bulk sending and delivery providers — [PR-037](../PR-037-communications/README.md).
- Trigger / action automation rules — [PR-045](../PR-045-automation/README.md).
- Holiday calendars and weekend roll-over of statutory dates; these belong in versioned compliance rules.

---

## Dependencies

Upstream (this batch builds on):

| PR | Why |
|---|---|
| [PR-002](../PR-002-authentication/README.md) | Bearer JWT authentication (`get_current_user`) |
| [PR-003](../PR-003-tenancy/README.md) | `X-Tenant-ID` resolution, `TenantContext`, `tenants` table |
| [PR-006](../PR-006-entity-master/README.md) | `entities` table referenced by `compliance_calendar_events.entity_id` |
| [PR-012](../PR-012-financial-year/README.md) | `entity_financial_years` table referenced by `financial_year_id` |
| [PR-014](../PR-014-compliance-engine/README.md) | `compliance_items` table referenced by events and reminder history; migration `0014_compliance_engine` is the `down_revision` |

Downstream (relies on this batch):

| PR / consumer | Why |
|---|---|
| [PR-016](../PR-016-workflow-tasks/README.md) | Migration `0016_workflow_tasks` revises `0015_compliance_calendar_reminders`; the calendar mock screen has a "Create Task" action |
| [PR-037](../PR-037-communications/README.md) | Target delivery path for email / SMS reminders (not connected) |
| [PR-045](../PR-045-automation/README.md) | Target consumer of reminder and escalation triggers (not connected) |
| Main dashboard | `frontend/src/pages/dashboard/DashboardPage.tsx` calls `listCalendarEvents()` with a month range for its mini calendar and agenda, and links to `#compliance/calendar` |

---

## As-Built Implementation Map

| Layer | Path |
|---|---|
| Models | `backend/app/models/compliance_calendar_event.py`, `compliance_reminder_rule.py`, `compliance_reminder_history.py` |
| Model registration | `backend/app/models/__init__.py` |
| Migration | `backend/migrations/versions/0015_compliance_calendar_reminders.py` |
| Schemas | `backend/app/schemas/compliance_calendar.py` |
| Router | `backend/app/api/v1/compliance_calendar.py` |
| Router registration | `backend/app/api/router.py` (`compliance_calendar_router`, prefix `settings.api_prefix`) |
| Worker placeholders (no logic) | `backend/app/workers/reminder_tasks.py`, `celery_app.py`, `compliance_tasks.py` |
| Notification store (built outside this batch; not called by this module) | `backend/app/models/notification.py`, `backend/app/api/v1/notifications.py`, `backend/app/services/notifications.py` |
| Frontend pages | `frontend/src/pages/compliance/ComplianceCalendarPage.tsx`, `ReminderRulesPage.tsx` |
| Frontend API client | `frontend/src/api/complianceCalendar.ts` |
| Hash routes | `frontend/src/App.tsx` (`#compliance/calendar`, `#compliance/reminder-rules`) |
| Sidebar | `frontend/src/app/navigation.ts` (group `compliance`) |
| Other consumer | `frontend/src/pages/dashboard/DashboardPage.tsx` |
| Tests | `backend/tests/test_compliance_calendar_models.py` |
| Generator script | `scripts/P015.ps1` |

The working tree differs from the generator script in one place that matters here: the script patched `App.tsx` with `if (hash === ...)` branches, while the routes are now entries in the `staticRoutes` map.

---

## Known Gaps

1. **Scheduler built, in-app delivery only.** Since 2026-10-31 the scheduler (`app/workers/scheduler.py`, job
   `compliance_reminders`, `app/services/scheduler/compliance_reminders.py`) evaluates every active reminder rule
   once a day per tenant against open compliance items (compliance-type and priority filters, `days_before_due`,
   `repeat_interval_days`), raises an in-app notification for the item owner (else the compliance-type default owner,
   else owners/admins) and records a `compliance_reminder_history` row (`SENT`, `SKIPPED`, `FAILED`), once per
   rule + item + due date + repeat. Every pass also delivers `QUEUED` history rows whose `scheduled_at` has passed
   (automation `SET_REMINDER`). Still open: EMAIL / SMS / push rules are recorded as `SKIPPED` (no provider);
   `stop_on_completion = false` is not honoured (closed items are never reminded); the statutory evaluator in
   `app/compliance/` is not involved (reminders read `compliance_items.due_date`). The worker placeholders
   `reminder_tasks.py` / `celery_app.py` remain unused.
2. **Calendar events are not derived from compliance items.** An event exists only if an admin posts it. Changing the `due_date` or `status` of a compliance item does not touch any event, so the calendar can disagree with the checklist.
3. **Events cannot be changed.** There is no route to update, reschedule, complete or delete an event, none to delete a reminder rule and none to update a reminder-history row (a `QUEUED` row can never become sent or failed).
4. **Linked records are only partly checked.** `compliance_item_id` and `entity_id` on an event are checked against the tenant (`400 Invalid compliance item` / `400 Invalid entity`), but `financial_year_id` on an event and `reminder_rule_id` on a history row are stored without verifying that they belong to the calling tenant.
5. **Buckets are fixed and incomplete.** The due-soon window is a literal 7 days in the router (the frontend helper `frontend/src/utils/compliance.ts` uses 15 days for compliance items), "today" is the local date of the server, there is no completed bucket, and the upcoming and due-soon buckets do not exclude completed events.
6. **No today / week / month views.** The calendar page is a paginated table. There is no calendar grid, no selected-date panel and none of the mock-screen actions (Open Compliance, Create Task, Add Reminder, Reschedule Internal Target).
7. **No escalation for reminder rules.** Nothing models an escalation level, target or delay on a reminder rule (automation rules can escalate, see PR-045).
8. **Free-text status fields.** `status`, `event_type`, `priority`, `channel` and `reminder_status` accept any string within the length limit; there is no enumeration or check constraint.
9. **No audit trail.** Reminder rules are updated in place; no history table or audit event records who changed a rule or who logged a reminder.
10. **No pagination** on any list route (flagged `UNBOUNDED_QUERY` and `PAGINATION` for `compliance_calendar.py` in `docs/audits/pr057-performance-query-hardening.md`).
11. **The calendar reads compliance items, not calendar events, for due dates.** Because nothing turns an item into a calendar event, the calendar shows items by their due date and adds only calendar events not linked to a shown item; states (overdue, due soon) are derived in the browser from the due date. The Reminder Rules page still has no error state (`docs/audits/pr058-frontend-ux-accessibility.md`).
12. **Tests cover model construction only.** No API, tenant-isolation, authorization, bucket or frontend test exists for this module.

---

## Mock Screens

| Screen | Image | Prompt |
|---|---|---|
| Compliance Calendar | `specs/mockscreens/13-compliance/13.2 compliance-calendar.png` | `specs/mockscreens/prompts/13-compliance/compliance-calendar.md` |
| Notifications Panel (reminder surface) | `specs/mockscreens/01-global-shell/1.7 notifications-panel.png` | `specs/mockscreens/prompts/01-global-shell/notifications-panel.md` |
| Compliance Settings (reminder offsets, escalation rules) | `specs/mockscreens/24-settings/24.1 compliance-settings.png` | `specs/mockscreens/prompts/24-settings/compliance-settings.md` |

There is no dedicated mock screen for Reminder Rules or for reminder history. The Compliance Settings prompt carries the "Add Reminder Rule" action; `frontend/src/pages/settings/ComplianceSettingsPage.tsx` is a `PendingScreen` placeholder.

---

## Document Index

| File | Content |
|---|---|
| [README.md](README.md) | Overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Domain model, flow, platform-rule compliance, definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-CAL-*` requirements with status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria and sign-off table |
| [API.md](API.md) | Every route in `compliance_calendar.py` with fields, status codes and examples |
| [DATABASE.md](DATABASE.md) | The three tables, keys, indexes and integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, screens, API calls and gaps against the mock screen |
| [BACKEND.md](BACKEND.md) | Module layout, handlers, rules enforced, target scheduler and service layer |
| [SECURITY.md](SECURITY.md) | Tenant isolation, authorization matrix, recipient data, threats |
| [TESTING.md](TESTING.md) | Test inventory, gaps, required tests, commands |
| [MIGRATION.md](MIGRATION.md) | Revision `0015_compliance_calendar_reminders`, objects created, downgrade |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist with statically verified items ticked |
| [BATCH_STATUS.md](BATCH_STATUS.md) | Original generator validation steps (kept from `P015.ps1`) |

---

## Related Documentation

- [docs/architecture/compliance-engine.md](../../docs/architecture/compliance-engine.md)
- [docs/architecture/event-driven-design.md](../../docs/architecture/event-driven-design.md)
- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md)
- [docs/database/compliance-model.md](../../docs/database/compliance-model.md)
- [docs/api/pagination.md](../../docs/api/pagination.md)
- [docs/security/authorization.md](../../docs/security/authorization.md)
- [docs/security/audit-logging.md](../../docs/security/audit-logging.md)
- [docs/testing/compliance-tests.md](../../docs/testing/compliance-tests.md)
- [DESIGN.md](../../DESIGN.md) — look and feel for the calendar and reminder screens
- [SECURITY.md](../../SECURITY.md) — current platform security behaviour and known gaps
