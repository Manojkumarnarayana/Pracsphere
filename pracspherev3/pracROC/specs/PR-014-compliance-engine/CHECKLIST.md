# PR-014-compliance-engine — CHECKLIST.md

## 1. Purpose

This is the implementation checklist for **PR-014 — Compliance Engine**. A box is ticked only where the source file was opened during the static review and the stated content was seen. Runtime items (migration applied, tests run, screens exercised, acceptance) are left open because nothing was executed.

The original checklist had nine items — Models, Schemas, APIs, Migration, Dashboard, Items, Rules, History, Tests. They are expanded below.

---

## 2. Models

- [x] `ComplianceRule` in `backend/app/models/compliance_rule.py` (table `compliance_rules`)
- [x] `ComplianceRuleApplicability` in `backend/app/models/compliance_rule_applicability.py`
- [x] `ComplianceItem` in `backend/app/models/compliance_item.py`
- [x] `ComplianceItemHistory` in `backend/app/models/compliance_item_history.py`
- [x] All four imported in `backend/app/models/__init__.py`
- [x] Every model has a NOT NULL, indexed `tenant_id` with FK to `tenants.id`
- [ ] Rule version, effective dates and source reference columns
- [ ] Unique rule code per tenant
- [ ] Constrained status / priority / trigger-type vocabulary
- [ ] Exceptions model

---

## 3. Schemas

- [x] `ComplianceRuleCreate`, `ComplianceRuleUpdate`, `ComplianceRuleRead` in `backend/app/schemas/compliance.py`
- [x] `ComplianceItemCreate`, `ComplianceItemUpdate`, `ComplianceItemRead`
- [x] `ComplianceHistoryCreate`, `ComplianceHistoryRead`
- [ ] Applicability schemas
- [x] `created_at` / `updated_at` in `ComplianceItemRead`; `created_at` in `ComplianceHistoryRead`
- [ ] Timestamps in `ComplianceRuleRead`
- [ ] Enumerated status and priority values
- [ ] Pagination envelope

---

## 4. APIs

- [x] Router `backend/app/api/v1/compliance.py` registered in `backend/app/api/router.py` under `/api/v1`
- [x] `GET` / `POST /compliance/rules`
- [x] `GET` / `PATCH /compliance/rules/{rule_id}`
- [x] `GET` / `POST /compliance/items`
- [x] `GET` / `PATCH /compliance/items/{item_id}`
- [x] `GET` / `POST /compliance/items/{item_id}/history`
- [x] Every select filtered by `context.tenant.id`
- [x] Entity, financial-year and rule references validated against the tenant
- [x] `owner_user_id` validated against active tenant membership (`validate_owner`) on create and on owner change
- [x] Mutations guarded by `require_admin`
- [ ] Applicability endpoints
- [ ] Generation / evaluation endpoint
- [ ] Summary endpoint for the dashboard
- [ ] Pagination on list endpoints
- [ ] Duplicate rule code rejected with 409
- [ ] Constraint violations mapped to 4xx
- [ ] Permission codes instead of the role check

---

## 5. Rule Engine

- [x] Placeholder modules exist: `backend/app/compliance/{applicability,due_dates,engine,evaluator,rule_loader}.py` (comment only)
- [ ] Applicability evaluation
- [ ] Condition evaluator with typed comparison
- [ ] Due-date computation from `due_date_basis` and `due_offset_days`
- [ ] Exceptions applied to due dates
- [ ] Idempotent item generation for a financial year
- [ ] Event-triggered item generation
- [ ] Rule library under `compliance-rules/` and loader
- [ ] `backend/scripts/rebuild_compliance.py` implemented
- [ ] Service layer in `backend/app/services/compliance/`
- [ ] Repository in `backend/app/repositories/compliance.py`
- [ ] Background worker for scheduled generation

---

## 6. History and Audit

- [x] Status change in `update_item` writes a `STATUS_CHANGED` history row with `from_status` and `to_status`
- [x] `create_item_history` takes the actor from `context.user.id`, not from the payload
- [x] Automatic `STATUS_CHANGED` and `OWNER_CHANGED` rows in `update_item` record `changed_by_id=context.user.id`
- [x] `update_item` stamps `completed_date` when the status moves into `DONE_STATUSES`
- [x] No route updates or deletes history
- [ ] Automatic history records `event_at` and, for owner changes, the old and new owner
- [ ] Item creation and due-date, priority and notes changes recorded
- [ ] Rule creation and changes audited
- [ ] Rule versions preserved
- [ ] Maker-checker on rule changes

---

## 7. Migration

- [x] `backend/migrations/versions/0014_compliance_engine.py` exists with `revision = "0014_compliance_engine"`
- [x] `down_revision = "0013_documents"`
- [x] `upgrade()` creates the four tables, 11 foreign keys and 11 indexes
- [x] `downgrade()` drops the four tables in reverse order
- [x] Migration columns match the models
- [ ] `python -m alembic upgrade head` run on a clean database
- [ ] `python -m alembic downgrade` to `0013_documents` run
- [ ] Follow-up revision for versioning, uniqueness, constraints and indexes

---

## 8. Frontend

### 8.1 Dashboard

- [x] `frontend/src/pages/compliance/ComplianceDashboardPage.tsx` routed at `#compliance` in `frontend/src/App.tsx`
- [x] Calls `listComplianceItems`
- [x] Shows Total, Upcoming, Due Soon, Overdue, Completed and Under Review cards and item panels
- [x] Loading, empty and error states
- [x] Refetch on organisation change (`useTenantQuery`)
- [x] Entity and owner shown by name
- [ ] Financial year shown and filterable
- [x] Filters, charts and Add / Export actions of `13.4 compliance-dashboard.png` (Generate Checklist and Send Reminder omitted)
- [x] Shared `ui` primitives per root `DESIGN.md`

### 8.2 Items

- [x] Item table present on the dashboard
- [x] Item create, owner and status change (checklist detail panel)
- [x] Item history view (checklist "Latest Activity")
- [x] Derived overdue / due-soon indicator on the compliance pages (`complianceState`)
- [ ] Item edit of title, type, form and due date

### 8.3 Rules

- [x] `frontend/src/pages/compliance/ComplianceRulesPage.tsx` routed at `#compliance/rules`
- [x] Calls `listComplianceRules` and shows active state
- [ ] Rule create and edit forms
- [ ] Applicability editor
- [ ] Rule version history

### 8.4 Checklist

- [x] `frontend/src/pages/compliance/ComplianceChecklistPage.tsx` routed at `#compliance/checklist`
- [x] Screen implemented with stages derived from the item status (`frontend/src/utils/complianceLifecycle.ts`)
- [ ] Backend checklist data model

### 8.5 Shared

- [x] `frontend/src/api/compliance.ts` with `listComplianceRules` and `listComplianceItems`
- [x] `frontend/src/utils/compliance.ts` bucket helper
- [x] Sidebar group `compliance` in `frontend/src/app/navigation.ts` with Dashboard, Checklist and Rules entries
- [ ] Client functions for create, read-one, update and history
- [ ] Permission-aware actions

---

## 9. Tests

- [x] `backend/tests/test_compliance_models.py` exists with four model tests
- [x] `backend/tests/test_compliance_work_api.py` contains three `update_item` handler tests (completion stamp and actor, owner rejection, owner history)
- [ ] `python -m pytest tests/test_compliance_models.py tests/test_compliance_work_api.py -q` run
- [ ] HTTP-level API tests for every route
- [ ] Tenant-isolation tests
- [ ] Authorization tests
- [ ] Engine tests
- [ ] Frontend unit and component tests
- [ ] `npx tsc --noEmit`, `npm run build`, `npm run test` run

---

## 10. Remediation from Committed Audit Reports

- [ ] PR-055 `LOW - INDEX_COVERAGE`: index `compliance_item_history.changed_by_id`
- [ ] PR-056 `INFO - AUTHORIZATION`: confirm or replace the membership-role guard in `backend/app/api/v1/compliance.py`
- [ ] PR-057 `MEDIUM - UNBOUNDED_QUERY` and `MEDIUM - PAGINATION`: bound and paginate the list endpoints
- [ ] PR-058 `LOW - LOADING_STATE`, `ERROR_STATE`, `RESPONSIVE`: both wired compliance pages

---

## 11. Documentation and Acceptance

- [x] The 12 standard documents exist in `specs/PR-014-compliance-engine/`
- [x] `BATCH_STATUS.md` retained
- [ ] Manual smoke script in [TESTING.md](TESTING.md) performed
- [ ] Acceptance criteria in [ACCEPTANCE.md](ACCEPTANCE.md) verified
- [ ] Sign-off recorded

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
