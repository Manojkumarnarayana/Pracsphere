# PR-015-compliance-calendar-reminders — CHECKLIST.md

## 1. Purpose

This is the implementation checklist for PR-015 (Compliance Calendar & Reminders). A box is ticked only where the item was verified by opening the source file during the static review of 2026-10-03. A tick means "present in source", not "works". Runtime items and everything the code does not yet contain are left open.

The original checklist had nine items: Models, Schemas, APIs, Migration, Calendar, Due Soon, Overdue, Reminder Rules, Tests. They are covered in sections 2 to 7 below.

---

## 2. Models and migration

- [x] `ComplianceCalendarEvent` model exists (`backend/app/models/compliance_calendar_event.py`).
- [x] `ComplianceReminderRule` model exists (`backend/app/models/compliance_reminder_rule.py`).
- [x] `ComplianceReminderHistory` model exists (`backend/app/models/compliance_reminder_history.py`).
- [x] All three models are imported in `backend/app/models/__init__.py`.
- [x] Every table has a non-null, indexed `tenant_id` foreign key to `tenants.id`.
- [x] Migration `0015_compliance_calendar_reminders` exists with `down_revision = "0014_compliance_engine"`.
- [x] Migration creates the three tables, eight foreign keys and eight indexes that match the models.
- [x] `downgrade()` drops the three tables in reverse dependency order.
- [ ] Composite index on `(tenant_id, event_date)`.
- [ ] Check constraints or enumerations for status, event type, priority, channel and reminder status.
- [ ] Unique key that prevents duplicate reminder attempts.
- [ ] Actor columns on rules, events and history.
- [ ] Escalation storage.

---

## 3. Schemas and API

- [x] Schemas `CalendarEventCreate`, `CalendarEventRead`, `ReminderRuleCreate`, `ReminderRuleUpdate`, `ReminderRuleRead`, `ReminderHistoryCreate`, `ReminderHistoryRead` exist (`backend/app/schemas/compliance_calendar.py`).
- [x] Router `backend/app/api/v1/compliance_calendar.py` declares seven routes.
- [x] Router is included in `backend/app/api/router.py` under `settings.api_prefix`.
- [x] `GET /compliance/calendar` supports `start_date`, `end_date`, `bucket` and `entity_id`.
- [x] Upcoming bucket present in source.
- [x] Due Soon bucket present in source (fixed 7-day window).
- [x] Overdue bucket present in source (excludes status `COMPLETED`).
- [x] Reminder rules: list, create and partial update present in source.
- [x] Reminder history: list and create present in source.
- [ ] Completed bucket.
- [ ] Financial-year, status, compliance-type and owner filters on the calendar.
- [ ] Tenant-configurable due-soon window; tenant time zone for "today".
- [ ] Event read-by-id, update, reschedule, complete and delete routes.
- [ ] Reminder rule delete / retire route.
- [ ] Pagination on the three list routes.
- [ ] `created_at` / `updated_at` in read models.
- [ ] Unknown `bucket` value rejected.

---

## 4. Tenancy, authorization and audit

- [x] Every `select` in the router filters on `tenant_id == context.tenant.id`.
- [x] Inserts take `tenant_id` from the tenant context, never from the body.
- [x] `compliance_item_id` is validated against the tenant on both create routes.
- [x] `entity_id` is validated against the tenant on event creation (`400 Invalid entity`).
- [x] All four mutation handlers call `require_admin`.
- [ ] `financial_year_id` and `reminder_rule_id` validated against the tenant.
- [ ] Permission codes defined, seeded and enforced in place of `require_admin`.
- [ ] Audit record for rule creation and change.
- [ ] Audit record for event creation and change.
- [ ] Reminder history writable only by the system; not fabricable by an API caller.
- [ ] `recipient` withheld from users without the manage permission.

---

## 5. Scheduling, delivery and escalation

- [x] `backend/app/workers/reminder_tasks.py` confirmed to be a placeholder (comment only).
- [ ] Calendar events derived from compliance items and kept in step.
- [ ] Worker application configured (`backend/app/workers/celery_app.py` is a placeholder).
- [ ] Scheduler evaluates active rules and queues reminders at `due_date - days_before_due`.
- [ ] Recurring reminders every `repeat_interval_days`.
- [ ] `stop_on_completion` honoured.
- [ ] `compliance_type` and `priority_filter` honoured.
- [ ] De-duplication across scheduler runs.
- [ ] In-app delivery and notification record.
- [ ] External delivery through an integration adapter (depends on PR-037).
- [ ] Delivery outcome written back to reminder history; bounded retry.
- [ ] Escalation rules and escalation reminders.
- [ ] Per-tenant and per-recipient volume limits.

---

## 6. Frontend

- [x] `ComplianceCalendarPage` exists and calls `listCalendarEvents` (wired; not a `PendingScreen`).
- [x] `ReminderRulesPage` exists and calls `listReminderRules` (wired; not a `PendingScreen`).
- [x] Hash routes `#compliance/calendar` and `#compliance/reminder-rules` are in `staticRoutes` in `frontend/src/App.tsx`.
- [x] Sidebar entries "Compliance Calendar" and "Reminder Rules" are in `frontend/src/app/navigation.ts`.
- [x] Status filter (derived states) present on the calendar page.
- [x] API client `frontend/src/api/complianceCalendar.ts` exposes `listCalendarEvents` and `listReminderRules`.
- [x] Month view with a selected-date panel.
- [ ] Week view.
- [x] Entity, compliance type, owner and status filters.
- [x] Due Today / Due This Week / Overdue / Completed This Month cards (counted in the browser from item dates).
- [x] Entity shown by name.
- [x] Open Compliance and Create Task actions.
- [ ] Add Reminder and Reschedule Internal Target actions.
- [ ] Reminder-rule create / edit / deactivate form and client functions.
- [ ] Reminder history view.
- [x] Calendar: loading, empty and error states; `useTenantQuery` for fetching.
- [ ] Reminder Rules: loading, empty and error states.
- [x] Calendar: shared `DESIGN.md` primitives adopted; responsive layout.
- [ ] Permission-aware controls.

---

## 7. Tests

- [x] `backend/tests/test_compliance_calendar_models.py` exists with three model-construction tests.
- [ ] API tests for all seven routes.
- [ ] Tenant-isolation tests.
- [ ] Authorization tests (member versus admin).
- [ ] Bucket boundary tests with a controlled clock.
- [ ] Validation tests.
- [ ] Scheduler, delivery and escalation tests.
- [ ] Frontend component tests.
- [ ] End-to-end test for the calendar flow.

---

## 8. Documentation

- [x] The 12 standard spec documents exist in this folder.
- [x] `BATCH_STATUS.md` from the generator is retained.
- [x] [API.md](API.md) lists every route declared in the router.
- [x] [DATABASE.md](DATABASE.md) matches the models and the migration.
- [ ] `docs/architecture/compliance-engine.md` and `docs/database/compliance-model.md` cross-checked against this spec after the scheduler design is agreed.

---

## 9. Runtime verification (not performed)

- [ ] `cd backend && python -m alembic upgrade head` applies cleanly.
- [ ] `cd backend && python -m alembic heads` shows a single head.
- [ ] `cd backend && python -m alembic downgrade -1` and re-upgrade round trip.
- [ ] `cd backend && python -m pytest tests/test_compliance_calendar_models.py -q`.
- [ ] `cd backend && python -m pytest -q`.
- [ ] `cd frontend && npx tsc --noEmit`.
- [ ] `cd frontend && npm run build`.
- [ ] `cd frontend && npm run test`.
- [ ] Manual smoke script in [TESTING.md](TESTING.md) section 6.
- [ ] Acceptance sign-off in [ACCEPTANCE.md](ACCEPTANCE.md).

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
