# PR-019-annual-filing — CHECKLIST.md

## 1. Purpose

Implementation checklist for **PR-019 — Annual Filing**. A box is ticked only where the item was verified
by opening the source file (existence and static content). Runtime items — migrations applied, tests run,
type-check, build, manual smoke, acceptance — stay unticked until someone runs them and records the result.

---

## 2. Database and Migration

- [x] Model `AnnualFilingWorkspace` exists (`backend/app/models/annual_filing_workspace.py`)
- [x] Model `AnnualFilingChecklistItem` exists (`backend/app/models/annual_filing_checklist_item.py`)
- [x] Model `AnnualFilingHistory` exists (`backend/app/models/annual_filing_history.py`)
- [x] The three models are imported in `backend/app/models/__init__.py`
- [x] Migration `0019_annual_filing` exists with `down_revision = "0018_validation_engine"`
- [x] Migration creates the three tables with the same columns as the models
- [x] `tenant_id` is non-null, indexed and a foreign key on all three tables
- [x] Unique constraint `uq_annual_filing_workspace_tenant_entity_fy` is declared in model and migration
- [x] `downgrade()` drops the three tables child-first
- [ ] Unique constraint on checklist (`workspace_id`, `code`)
- [ ] Check constraints or lookup for status values
- [ ] Index on `annual_filing_history.user_id`
- [ ] History rows retained when a workspace is removed (no cascade)
- [ ] Columns for due dates, AGM date, assignees, review state, form and rule versions
- [ ] `alembic upgrade head` run and recorded
- [ ] `alembic downgrade` to `0018_validation_engine` run and recorded

---

## 3. Backend

- [x] Schemas exist in `backend/app/schemas/annual_filings.py` (nine classes, including `AnnualFilingTrackingRead`)
- [x] Router `backend/app/api/v1/annual_filings.py` declares ten routes, including `GET /annual-filings/tracking`
- [x] Router is registered in `backend/app/api/router.py` under `settings.api_prefix`
- [x] Entity and financial year are validated against the tenant (`validate_entity_and_fy`)
- [x] Duplicate workspace returns 409 (pre-insert check)
- [x] Default checklist of seven items is created with the workspace
- [x] `WORKSPACE_CREATED` and `WORKSPACE_STATUS_CHANGED` history rows are written
- [x] Status strings are upper-cased on write
- [x] `create_history` takes `user_id` from `context.user.id`
- [ ] Status vocabulary defined and validated
- [ ] Status transition rules enforced
- [ ] `readiness_status` derived from required checklist items
- [ ] MGT-7 / MGT-7A and XBRL applicability derived from versioned compliance rules
- [ ] Checklist generated from a versioned template instead of the hard-coded list
- [ ] Link to AOC-4 and MGT-7 / MGT-7A form instances (PR-017) and validation runs (PR-018)
- [ ] Link to the AGM meeting record (PR-024)
- [ ] Link to annual documents (PR-013)
- [ ] Link to the XBRL workspace (PR-030)
- [ ] Preparer / reviewer / signatory assignment and maker-checker approval
- [ ] Pagination on list routes
- [ ] Unique-constraint violation mapped to 409
- [ ] `null` for non-nullable fields rejected in `PATCH`
- [ ] Service layer extracted from the router

---

## 4. Security, Tenancy and Audit

- [x] Every route depends on `get_tenant_context` (authentication and membership)
- [x] Every `select` in the router filters by `tenant_id`
- [x] Mutating routes call `require_admin`
- [x] A workspace of another tenant resolves to 404 (`get_workspace_or_404`)
- [ ] Permission codes for annual filing defined and enforced (PR-047)
- [ ] Actor recorded on system-written history rows
- [ ] History written for every status, readiness and checklist change
- [ ] History append-only; `POST …/history` restricted or removed
- [ ] Central audit event written for mutations (PR-048)
- [ ] `notes` fields length-bounded
- [ ] Tenant-isolation behaviour demonstrated by tests

---

## 5. Frontend

- [x] API client `frontend/src/api/annualFilings.ts` exists with five read functions and `createAnnualFiling`, `updateAnnualFiling`, `updateAnnualFilingChecklistItem`
- [x] `AnnualFilingDashboardPage.tsx` is wired to `listAnnualFilingTracking` and `createAnnualFiling` (not a `PendingScreen`)
- [x] `AnnualFilingWorkspacePage.tsx` is wired to `getAnnualFiling`, `listAnnualFilingChecklist`, `listAnnualFilingHistory` (not a `PendingScreen`)
- [x] Hash route `#annual-filings` is in `staticRoutes` in `frontend/src/App.tsx`
- [x] Hash route `#annual-filings/<id>` is in `patternRoutes` in `frontend/src/App.tsx`
- [x] Sidebar entry `Annual Filing` exists under `MCA / ROC` in `frontend/src/app/navigation.ts`
- [x] Create-workspace form ("Open FY Workspace" modal on the dashboard)
- [x] Dashboard shows entity name, CIN and FY label
- [x] Dashboard has the FY, Company, AOC-4 and MGT-7 / 7A filters and the four summary cards of the mock screen
- [x] Dashboard uses `QueryState`, `useTenantQuery` and the shared `ui` primitives
- [ ] Client functions for adding checklist items and history entries
- [ ] Status editing and checklist ticking in the workspace (client functions exist, unused)
- [ ] Workspace page shows entity name and FY label instead of identifiers
- [ ] Owner filter, assignees and document readiness from the mock screen
- [ ] Actions: Prepare AOC-4, Prepare MGT-7, Validate
- [ ] Workspace page loading / empty / error states through `QueryState`
- [ ] Workspace page fetches through `useTenantQuery`
- [ ] Workspace page uses shared `ui` primitives (`KeyValueGrid`, `StatusTag`, `ActivityList`)
- [ ] Permission-aware rendering of write actions
- [ ] `npx tsc --noEmit` run and recorded
- [ ] `npm run build` run and recorded

---

## 6. Tests

- [x] `backend/tests/test_annual_filing_models.py` exists with four test functions
- [x] `backend/tests/test_mca_slice_endpoints.py` contains `test_annual_tracking_adds_fy_label_and_checklist_progress`
- [ ] API tests for the ten routes
- [ ] Tenant-isolation tests
- [ ] Authorization tests (member versus admin)
- [ ] Validation tests
- [ ] Migration upgrade / downgrade test
- [ ] Frontend tests for both pages
- [ ] `python -m pytest tests/test_annual_filing_models.py -q` run and recorded
- [ ] Full backend suite run and recorded
- [ ] `npm run test` run and recorded
- [ ] Manual smoke script in [TESTING.md](TESTING.md) performed and recorded

---

## 7. Documentation and Acceptance

- [x] Twelve spec documents present in `specs/PR-019-annual-filing/`
- [x] Statutory references carry the rule / form-definition caveat
- [ ] `docs/roc/annual-filing.md` cross-checked against this spec by a compliance reviewer
- [ ] Acceptance criteria in [ACCEPTANCE.md](ACCEPTANCE.md) observed
- [ ] Sign-off table completed

---

## 8. Remediation Backlog (ordered)

1. Define status vocabularies and transitions; validate in schemas and add constraints.
2. Record actor and time on every history row; write history for all changes; make it append-only.
3. Replace `require_admin` with permission codes; separate preparer and reviewer.
4. Add API, tenant-isolation and authorization tests.
5. Add pagination and a dashboard summary endpoint that returns entity names, FY labels and due dates.
6. Derive applicability and the checklist from versioned rules and templates.
7. Link form instances, validation, AGM, documents, XBRL workspace and filing records.
8. Add maker-checker approval and assignees.
9. Build the workspace write UI on the existing client functions, resolve names on the workspace page and
   add its error state; complete the dashboard's assignee, document-readiness and form actions.
10. Decide the relationship with `financial_year_readiness` (PR-012) and remove the duplication.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
