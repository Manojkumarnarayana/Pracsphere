# PR-020-event-filing — CHECKLIST.md

## 1. Purpose

This is the implementation checklist for **PR-020 — Event-Based Filings**. A ticked box means the item was verified by opening the source file in the working tree (existence and static content). It does not mean the code was run. Runtime items and target-state items remain unticked.

---

## 2. Specification

- [x] Spec folder `specs/PR-020-event-filing/` contains the 12 standard documents.
- [x] Master-plan section "PR-020 — Event-Based Filings" read and reflected in [SPEC.md](SPEC.md).
- [x] Mock screen `specs/mockscreens/06-mca-roc/6.3 event-based-filing.png` and its prompt mapped in [FRONTEND.md](FRONTEND.md).
- [ ] Event catalogue, status vocabulary and transition table agreed with a compliance reviewer.
- [ ] Open questions in [SPEC.md](SPEC.md) section 12 resolved.

---

## 3. Database

- [x] Model `EventFilingWorkspace` exists (`backend/app/models/event_filing_workspace.py`).
- [x] Model `EventFilingChecklistItem` exists (`backend/app/models/event_filing_checklist_item.py`).
- [x] Model `EventFilingHistory` exists (`backend/app/models/event_filing_history.py`).
- [x] The three models are imported in `backend/app/models/__init__.py`.
- [x] `tenant_id` is non-null, indexed and references `tenants` on all three tables.
- [x] Workspace references `entities` (CASCADE), `entity_financial_years` (SET NULL), `compliance_items` (SET NULL).
- [x] Checklist and history reference the workspace with `ON DELETE CASCADE`.
- [x] History `user_id` references `users` with `ON DELETE SET NULL`.
- [ ] Index on `event_filing_history.user_id`.
- [ ] Unique constraint on checklist (`workspace_id`, `code`).
- [ ] Status columns constrained to a defined vocabulary.
- [ ] Assignment columns (responsible user, reviewer, signatory).
- [ ] Rule-version and form-version provenance columns.
- [ ] Composite indexes for list and due-date queries.
- [ ] Entity deletion does not destroy filing history.

---

## 4. Migration

- [x] `backend/migrations/versions/0020_event_filing.py` exists.
- [x] `revision = "0020_event_filing"`, `down_revision = "0019_annual_filing"`.
- [x] `upgrade()` creates the three tables and eight indexes.
- [x] `downgrade()` drops the three tables child-first.
- [x] `0021_filing_register.py` declares `down_revision = "0020_event_filing"`.
- [ ] `alembic upgrade head` run on a disposable database.
- [ ] `alembic downgrade` to `0019_annual_filing` run on a disposable database.
- [ ] `alembic heads` shows a single head.

---

## 5. Backend

- [x] Schemas exist in `backend/app/schemas/event_filings.py` (create / update / read for workspace and checklist; create / read for history; `EventFilingTrackingRead`).
- [x] Router `backend/app/api/v1/event_filings.py` declares ten routes (including `GET /event-filings/tracking`, declared before `/{workspace_id}`).
- [x] Router is included in `backend/app/api/router.py` under `settings.api_prefix`.
- [x] Every route depends on `get_tenant_context`.
- [x] Every query filters on `context.tenant.id`.
- [x] `validate_links()` checks entity, financial year and compliance item on create.
- [x] `create_event_filing()` inserts six default checklist items and a `WORKSPACE_CREATED` history row before a single commit.
- [x] `update_event_filing()` writes `WORKSPACE_STATUS_CHANGED` when `workspace_status` changes.
- [x] `create_history()` takes `user_id` from `context.user.id`.
- [x] Mutating routes call `require_admin()`.
- [ ] `update_event_filing()` validates `financial_year_id` and `compliance_item_id`.
- [ ] Automatic history rows carry actor and timestamp.
- [ ] Checklist and field changes recorded in history.
- [ ] Controlled event catalogue.
- [ ] Form code and due date resolved from versioned compliance rules.
- [ ] Checklist derived from rule / form definition instead of the hard-coded list.
- [ ] Status transitions enforced; readiness derived.
- [ ] Maker-checker steps.
- [ ] Permission-code authorization replaces `require_admin()`.
- [ ] Pagination on the four list routes.
- [ ] Database integrity errors mapped to 4xx.
- [ ] Service layer so source modules can open workspaces.
- [ ] `python -c "import app.main"` run.

---

## 6. Frontend

- [x] API client `frontend/src/api/eventFilings.ts` exists with `listEventFilings`, `listEventFilingTracking`, `createEventFiling`, `getEventFiling`, `updateEventFiling`, `listEventFilingChecklist`, `updateEventFilingChecklistItem`, `listEventFilingHistory`.
- [x] `EventFilingDashboardPage.tsx` is wired to the API (not a `PendingScreen`).
- [x] `EventFilingWorkspacePage.tsx` is wired to the API (not a `PendingScreen`).
- [x] `#event-filings` is in `staticRoutes` in `frontend/src/App.tsx`.
- [x] `#event-filings/<id>` is in `patternRoutes` in `frontend/src/App.tsx`.
- [x] Sidebar child "Event Based Filing" exists under group `mca` in `frontend/src/app/navigation.ts`.
- [x] Pages contain no MCA form logic (form code is typed by the user).
- [x] Dashboard "Create Event" modal calls `createEventFiling()`.
- [x] Dashboard summary cards Open Events, Due Soon, Overdue, Ready to File are present.
- [x] Dashboard fetches through `useTenantQuery` and wraps the table in `QueryState`.
- [x] Dashboard uses the shared `components/ui` primitives (`Page`, `StatCard`, `FilterBar`, `SectionCard`, `StatusTag`).
- [ ] API client functions for `POST …/checklist` and `POST …/history`.
- [ ] Edit, status change, mark filed on the workspace page.
- [ ] Checklist interaction on the workspace page.
- [ ] Send for Review / approve / reject.
- [ ] Due Date and Assigned User filters; server-side filtering.
- [ ] Entity, financial-year and user names instead of UUIDs on the workspace page.
- [ ] Workspace page loading, error and not-found states via `QueryState`.
- [ ] Workspace page data fetching via `useTenantQuery`.
- [ ] Workspace page on shared `components/ui` primitives and `DESIGN.md` styling.
- [ ] Permission-aware actions.
- [ ] `npx tsc --noEmit` run.
- [ ] `npm run build` run.

---

## 7. Security and Tenancy

- [x] No route is reachable without `get_current_user`.
- [x] Cross-tenant workspace ids resolve to 404 (`get_workspace_or_404`).
- [x] `tenant_id` is never taken from a request body.
- [x] `PATCH` schemas exclude `tenant_id`, `entity_id` and `id`.
- [ ] Cross-tenant / cross-entity link rejected on update.
- [ ] Read access restricted by permission.
- [ ] History append-only at database level.
- [ ] Manual history limited to notes.
- [ ] Security review of the module completed.

---

## 8. Tests

- [x] `backend/tests/test_event_filing_models.py` exists with four model tests.
- [ ] `pytest tests/test_event_filing_models.py` run.
- [ ] API tests for all ten routes.
- [ ] Tenant-isolation tests.
- [ ] Authorization tests.
- [ ] Validation tests.
- [ ] Migration upgrade / downgrade test.
- [ ] Frontend component tests.
- [ ] End-to-end test.
- [ ] `npm run test` run.

---

## 9. Audit Findings to Close

From the committed reports in `docs/audits/` (re-read before acting; they are regenerated).

- [ ] PR-055 `INDEX_COVERAGE`: index `event_filing_history.user_id`.
- [ ] PR-056 `AUTHORIZATION` (info): confirm or replace the membership-role guard in `event_filings.py`.
- [ ] PR-057 `UNBOUNDED_QUERY` and `PAGINATION`: bound and paginate list queries in `event_filings.py`.
- [ ] PR-057 `QUERY_EXECUTION`: review the `db.execute` calls (eight in the report, ten in the working tree) for repeated lookups.
- [ ] PR-058 `RAW_IDENTIFIER` (low): review in `EventFilingDashboardPage.tsx` (evidence `{row.id}` is the navigation template).
- [ ] PR-058 `ERROR_STATE` (low): fix in `EventFilingWorkspacePage.tsx`.

---

## 10. Documentation and Acceptance

- [x] README, SPEC, REQUIREMENTS, ACCEPTANCE, API, DATABASE, FRONTEND, BACKEND, SECURITY, TESTING, MIGRATION and CHECKLIST written from the working tree.
- [ ] `docs/roc/event-based-filing.md` reviewed against this spec.
- [ ] Manual smoke script in [TESTING.md](TESTING.md) performed.
- [ ] Evidence in [ACCEPTANCE.md](ACCEPTANCE.md) section 6 captured.
- [ ] Acceptance signed off.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.

---

## 11. Addendum A: Work Order Items (v1 backend built, frontend in progress)

- [x] Addendum A approved by the product owner (OQ-WO-1 to OQ-WO-4 answered 2026-10-05).
- [ ] Mock screens in FRONTEND section 12.3 produced and approved.
- [x] Migration `0061` for documents and the added columns (v1: no playbook, step or approval tables; playbooks in code, approval on the workspace). Built.
- [x] Playbook catalogue and change-of-name playbook (in code, versioned). Built.
- [x] Work order service rules, status machine, maker-checker. Built.
- [x] Document generation, versioning, Word and text export. Built. PDF: Partial (browser print view; no server-side PDF).
- [x] Evidence upload through the documents module. Built.
- [x] My Work task sync and engagement progress. Built (engagement progress is last-writer-wins when an engagement has several work orders).
- [x] Filing register write for `FILE_FORM` steps. Built.
- [ ] Permission codes seeded. Planned (v1 uses membership roles).
- [ ] Frontend: New Work Order modal, workspace, documents, review, My Work rows. In progress (separate change).
- [x] Backend tests (`backend/tests/test_work_orders.py`) including a full lifecycle replay. The Willfine end-to-end replay with real signed scans is Planned.
- [x] `docs/roc/event-based-filing.md` updated with the work order model.
- [ ] `MEETING` step linked to the meeting and resolution modules. Partial (completes when the special resolution is generated).
