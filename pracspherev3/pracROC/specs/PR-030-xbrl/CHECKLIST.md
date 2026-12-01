# PR-030-xbrl — CHECKLIST.md

## 1. Purpose

Implementation checklist for **PR-030 — XBRL**. A box is ticked only where the item was verified by opening the source file (existence or static content). Runtime items (migrations, tests, builds, manual smoke, sign-off) and unimplemented target items stay open.

---

## 2. Backend — models and schema

- [x] `backend/app/models/xbrl_workspace.py` defines `XbrlWorkspace` with `uq_xbrl_workspace_tenant_entity_fy`
- [x] `backend/app/models/xbrl_fact_mapping.py` defines `XbrlFactMapping` with `mapping_source`, `confidence`, `reviewed_by_user_id`, `reviewed_at`
- [x] `backend/app/models/xbrl_history.py` defines `XbrlHistory`
- [x] `backend/app/models/xbrl_validation_run.py` defines `XbrlValidationRun`
- [x] `backend/app/models/xbrl_validation_result.py` defines `XbrlValidationResult`
- [x] All five models are imported in `backend/app/models/__init__.py`
- [x] `backend/app/schemas/xbrl.py` defines create / update / read schemas for workspace, fact, history and the validation run, result and report schemas
- [ ] Status, severity and source columns constrained by enum or check constraint
- [ ] Taxonomy, context, unit, footnote and instance-document models
- [ ] Legacy scaffold `backend/app/models/xbrl.py` removed or documented as unused

## 3. Backend — migrations

- [x] `backend/migrations/versions/0030_xbrl.py` with `revision = "0030_xbrl"`, `down_revision = "0029_llp_compliance"`, three tables, unique constraint, seven indexes, `downgrade()` dropping the tables
- [x] `backend/migrations/versions/0052_compliance_xbrl_validation.py` with `down_revision = "0051_release_acceptance"`, two tables, four added columns, named foreign key, reversible `downgrade()`
- [x] `0031_financial_statements.py` declares `down_revision = "0030_xbrl"`
- [ ] Revision graph has a single head (`alembic heads`) — nine `0052_*` files share the parent `0051_release_acceptance` and are joined by the merge revision `0053_mockscreen_merge` (static reading; not executed)
- [ ] `alembic upgrade head` applied on a clean database
- [ ] `alembic downgrade -1` and re-upgrade verified for both revisions

## 4. Backend — router and service

- [x] `backend/app/api/v1/xbrl.py` declares the 12 routes listed in [API.md](API.md) section 3
- [x] Router registered in `backend/app/api/router.py` under `settings.api_prefix`
- [x] Every statement filters by `context.tenant.id`; `tenant_id` on inserts comes from the context
- [x] `validate_entity_and_fy` checks entity and financial year against the tenant and each other
- [x] Duplicate workspace returns 409
- [x] `require_admin` called at the top of every `POST` and `PATCH` handler
- [x] Automated mapping sources (`AI`, `AI_SUGGESTED`, `RULE_SUGGESTED`) cannot create an accepted mapping
- [x] Accepting a mapping records `reviewed_by_user_id`, `reviewed_at` and `FACT_MAPPING_ACCEPTED`; clearing records `FACT_MAPPING_CLEARED`
- [x] Fact `validation_status` is ignored on create and update and reset to `NOT_RUN` on content change
- [x] `backend/app/services/xbrl/validation.py` defines the eight checks, `validate_facts`, `parse_number`, `fact_validation_status`
- [x] `run_xbrl_validation` stores the run and results, updates fact and workspace statuses, refreshes counters and writes `VALIDATION_RUN`
- [x] `GET /xbrl/validation-runs` bounded by `limit` 1 – 1000
- [ ] Workspace `validation_status`, `prescutiny_status` and counters removed from the `PATCH` payload or made read-only
- [ ] Explicit `null` for required workspace fields rejected with 422
- [ ] Pagination and status filters on fact and history lists
- [ ] Permission codes replace `require_admin`
- [ ] Maker-checker separation between preparer and reviewer
- [ ] History records actor and every field change; central audit log writes
- [ ] Taxonomy loader and concept search
- [ ] Context, unit, dimension and footnote handling
- [ ] Instance XML generation stored as an immutable document version
- [ ] MCA validation / pre-scrutiny adapter
- [ ] Applicability from a versioned compliance rule
- [ ] Import of facts from financial-statement lines

## 5. Frontend

- [x] `frontend/src/api/xbrl.ts` exports reads plus `createXbrl`, `updateXbrl`, `createXbrlFact`, `updateXbrlFact`, `getXbrlValidation`, `runXbrlValidation`, `listXbrlValidationRuns`
- [x] `frontend/src/App.tsx` routes `#xbrl`, `#xbrl/mapping`, `#xbrl/validation`, `#xbrl/<id>/mapping`, `#xbrl/<id>/validation`, `#xbrl/<id>`
- [x] `frontend/src/app/navigation.ts` has the "XBRL" group with three children; mapping and validation carry a `pattern` for the id-scoped routes
- [x] `XbrlDashboardPage.tsx` uses `listXbrl`, `listXbrlValidationRuns`, `createXbrl` through `useTenantQuery` / the create modal
- [x] `XbrlWorkspacePage.tsx` uses `getXbrl`, `listXbrlHistory`
- [x] `XbrlMappingPage.tsx` (fact create / edit / accept / clear, validate) and `XbrlValidationPage.tsx` (run, report, trend, CSV exports) are built
- [ ] API client functions and types for workspace create / update, fact create / update, validate, validation report, validation runs
- [ ] Mapping Workspace wired to mock 11.1
- [ ] XBRL Validation wired to mock 11.3 (per workspace and workspace picker)
- [ ] Dashboard brought to mock 11.2 (filters, charts, due date, assigned user, actions)
- [ ] Entity names and financial-year labels instead of raw identifiers
- [ ] `useTenantQuery` / `QueryState` for caching, loading and error states
- [ ] Shared design-system primitives per `DESIGN.md`
- [ ] Permission-aware controls
- [ ] `npx tsc --noEmit` clean
- [ ] `npm run build` clean

## 6. Tests

- [x] `backend/tests/test_xbrl_models.py` exists (3 tests)
- [x] `backend/tests/test_compliance_xbrl_validation.py` exists (15 tests covering the checks, the validation endpoint, admin requirement, tenant scoping of statements and the human-review rules)
- [ ] `pytest tests/test_xbrl_models.py tests/test_compliance_xbrl_validation.py` executed and green
- [ ] API tests over `TestClient` against a database
- [ ] Two-tenant isolation tests
- [ ] Migration round-trip test
- [x] Route and sidebar tests for the id-scoped XBRL routes (`routes.test.tsx`, `navigation.test.ts`)
- [ ] Component tests and Playwright coverage for the XBRL screens
- [ ] `npm run test` executed

## 7. Security and compliance

- [x] Tenant isolation in every query (static reading)
- [x] Human review enforced for automated mapping sources
- [x] Validation results snapshot fact values; runs and results have no update or delete route
- [ ] Permission codes seeded and enforced
- [ ] Audit trail with actor for every mutation
- [ ] Evidence immutability for generated instance documents
- [ ] Deletion of workspaces with filing evidence blocked or archived
- [ ] Security review sign-off

## 8. Documentation

- [x] 12 spec documents present in `specs/PR-030-xbrl/`
- [x] Mock screens `11.1`, `11.2`, `11.3` and their prompts referenced
- [x] `docs/xbrl/*.md` completed (taxonomy, tagging, validation, XML generation, filing workflow, architecture) — each file holds a full document with a `Last reviewed` line (static check)
- [ ] `CHANGELOG.md` entry for the batch and for the validation extension (maintained by the team)

## 9. Acceptance

- [ ] Verification commands in [ACCEPTANCE.md](ACCEPTANCE.md) executed and evidence captured
- [ ] Target capabilities (section 4.8 of ACCEPTANCE.md) implemented
- [ ] Sign-off table completed

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
