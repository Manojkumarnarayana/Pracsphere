# PR-015-compliance-calendar-reminders — TESTING.md

## 1. Purpose

This document lists the tests that exist for the compliance calendar and reminder module, the gaps in that coverage, and the tests required before the batch can be accepted. **Nothing was executed in this review.** No statement here means that a test passes.

The original batch note asked for four things to be tested: calendar event tenant scope, event links to compliance item, reminder rule tenant scope, and reminder history links to item / rule. Section 2 shows how far the existing file goes.

---

## 2. Test inventory as built

File: `backend/tests/test_compliance_calendar_models.py` (the only test file for this module).

| Test function | What it does | What it asserts |
|---|---|---|
| `test_calendar_event_is_tenant_scoped` | Constructs `ComplianceCalendarEvent(tenant_id=..., title="AOC-4 Due", event_date=date(2026, 10, 30))` in memory | `row.tenant_id` equals the value passed in |
| `test_reminder_rule_is_tenant_scoped` | Constructs `ComplianceReminderRule(tenant_id=..., name="Seven Day Reminder")` | `row.tenant_id` equals the value passed in |
| `test_reminder_history_links_compliance_item` | Constructs `ComplianceReminderHistory(tenant_id=..., compliance_item_id=..., channel="IN_APP")` | `row.compliance_item_id` equals the value passed in |

These are model-construction tests. They use no database session and no HTTP client; they show that the classes import and accept the attributes. They do not test tenant isolation, despite the function names.

Against the original list: "event links to compliance item" and "reminder history links to rule" have no test.

Other files: no test in `backend/tests/` references the `compliance_calendar` router, its paths or migration `0015`. There is no component test for `ComplianceCalendarPage` or `ReminderRulesPage`; `frontend/src/app/routes.test.tsx` checks that both sidebar routes resolve, and `frontend/src/utils/complianceLifecycle.test.ts` covers the state rules the calendar uses.

---

## 3. Coverage gaps

1. No API test for any of the seven routes.
2. No test of `require_admin` (member receives `403`, admin succeeds).
3. No tenant-isolation test (a second tenant cannot list, or update by id, rows of the first).
4. No test of the `400 Invalid compliance item` branch on either create route or of the `400 Invalid entity` branch on event creation.
5. No test of the bucket boundaries, which depend on `date.today()`.
6. No test of `PATCH` partial-update semantics or the `404` branch.
7. No schema test for the numeric ranges and string lengths.
8. No migration test (upgrade / downgrade round trip).
9. No frontend component test and no end-to-end test.
10. No scheduler, delivery or escalation test, because that code does not exist.

---

## 4. Required tests for acceptance

All items below are `Planned`. The `api_client` fixture in `backend/tests/conftest.py` (a `TestClient` over the real application with dependency overrides restored after each test) is the intended entry point for API tests.

### 4.1 API

- [ ] `GET /api/v1/compliance/calendar` returns events ordered by `event_date`; `start_date` / `end_date` are inclusive.
- [ ] `bucket=UPCOMING`, `DUE_SOON`, `OVERDUE` return the documented sets on the boundary days (yesterday, today, today + 7, today + 8), with the clock controlled.
- [ ] `bucket=OVERDUE` excludes an event whose status is `COMPLETED`.
- [ ] `POST /api/v1/compliance/calendar/events` stores upper-cased `event_type`, `status`, `priority` and returns `201`.
- [ ] Reminder rule create, list (`is_active` filter) and partial update; `404` for an unknown rule id.
- [ ] Reminder history create and list (`compliance_item_id` filter, newest first).
- [ ] Error bodies carry `detail` and `error{code,message,request_id}`.
- [ ] List routes honour paging parameters (after pagination is added).

### 4.2 Tenant isolation

- [ ] Rows created in tenant A do not appear in any list for tenant B.
- [ ] `PATCH /compliance/reminder-rules/{rule_id}` with a rule of tenant A under tenant B returns `404`.
- [ ] `compliance_item_id` of tenant A is rejected with `400` under tenant B on both create routes.
- [ ] `entity_id` of tenant A is rejected with `400 Invalid entity` under tenant B on event creation.
- [ ] `financial_year_id` and `reminder_rule_id` of another tenant are rejected (after validation is added).

### 4.3 Authorization

- [ ] Each of the four mutation routes returns `403` for `membership_role = member` and succeeds for `owner` and `admin`.
- [ ] Each route returns `401` without a token and `400` without `X-Tenant-ID`.
- [ ] Permission-code checks (after `require_admin` is replaced).

### 4.4 Validation

- [ ] `title` shorter than 2 or longer than 240 characters returns `422`.
- [ ] `days_before_due` of -1 or 366 and `repeat_interval_days` of 0 return `422`.
- [ ] Explicit `null` for a non-nullable rule field on `PATCH` is rejected rather than reaching the database.
- [ ] Unknown `bucket`, status, channel and priority values are rejected (after enumerations are added).

### 4.5 Scheduler and delivery (after they exist)

- [ ] First reminder queued at `due_date - days_before_due`.
- [ ] Recurrence every `repeat_interval_days`; stop on completion.
- [ ] Rule filters by `compliance_type` and `priority_filter`; inactive rules ignored.
- [ ] Re-running the scheduler creates no duplicates.
- [ ] Delivery success and failure update the history row; retry is bounded.
- [ ] Escalation fires after the configured delay.
- [ ] Scheduler never crosses tenants.

### 4.6 Frontend

- [ ] `ComplianceCalendarPage` renders rows from a mocked `listCalendarEvents` and requests the selected bucket.
- [ ] `ReminderRulesPage` renders rows from a mocked `listReminderRules`.
- [ ] Loading, empty and error states (after they are added).
- [ ] Month / week view, filters and actions (after they are added).

### 4.7 End to end

- [ ] Sign in, select an organisation, open Compliance → Calendar, switch buckets, open Reminder Rules.
- [ ] Create a rule, create a compliance item due inside the window, run the scheduler, see the reminder in the notifications panel (after delivery exists).

---

## 5. Commands

```bash
cd backend && python -m pytest tests/test_compliance_calendar_models.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

None of these was run for this document.

---

## 6. Manual smoke script

The steps kept in [BATCH_STATUS.md](BATCH_STATUS.md), expanded. Use a local environment with migrations applied and an owner account.

1. Start the backend and the frontend; sign in and select an organisation.
2. Create a compliance item through PR-014 (`POST /api/v1/compliance/items`) and note its id.
3. `POST /api/v1/compliance/calendar/events` with `title`, `event_date` and the item id. Expect `201`.
4. `GET /api/v1/compliance/calendar` and repeat with `bucket=UPCOMING`, `DUE_SOON`, `OVERDUE`. Compare with the event date.
5. `POST /api/v1/compliance/reminder-rules`, then `PATCH` it with `{"is_active": false}`. Confirm with `GET ...?is_active=false`.
6. `POST /api/v1/compliance/reminder-history` for the item, then `GET ...?compliance_item_id=<id>`.
7. Repeat step 3 signed in as a plain member. Expect `403`.
8. Repeat step 4 with the `X-Tenant-ID` of a second organisation. Expect an empty list.
9. Open `#compliance/calendar` and `#compliance/reminder-rules`; confirm the rows appear and the bucket selector changes the list.
10. Open the dashboard and confirm the event date is marked on the mini calendar.

---

## 7. Test data needs

- Two tenants, each with an owner, an admin and a plain member.
- At least one entity and one financial year per tenant (PR-006, PR-012).
- Compliance items per tenant with due dates before today, today, within 7 days and beyond 7 days, in open and completed states (PR-014).
- Events dated yesterday, today, today + 7 and today + 8, one of them with status `COMPLETED`.
- Reminder rules: active and inactive, with and without `repeat_interval_days`, with and without `compliance_type` and `priority_filter`.
- A controllable clock for bucket and scheduler tests.
