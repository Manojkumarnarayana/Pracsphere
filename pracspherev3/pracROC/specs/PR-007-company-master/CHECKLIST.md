# PR-007-company-master — CHECKLIST.md

## 1. Purpose

This checklist tracks the implementation of the Company Master batch. A box is ticked only where the item was verified by opening the source file during the static review (existence and content). Items that need a running system, and items that are not built, are left open.

---

## 2. Database and migration

- [x] `backend/migrations/versions/0007_company_master.py` exists with `revision = "0007_company_master"` and `down_revision = "0006_entity_master"`.
- [x] The migration creates `company_profiles`, `company_office_history`, `company_capital_profiles`, `company_mca_sync_states`.
- [x] Each table has non-null `tenant_id` and `entity_id` with foreign keys (`ondelete="CASCADE"`) and an index on each.
- [x] Unique constraints `uq_company_profiles_tenant_entity`, `uq_company_capital_profiles_tenant_entity`, `uq_company_mca_sync_states_tenant_entity` are declared in both model and migration.
- [x] `downgrade()` drops the four tables.
- [x] `0008_llp_master` revises `0007_company_master` (chain continues).
- [x] `backend/migrations/versions/0052_clients_workspace.py` creates `company_master_history` with indexes on `tenant_id`, `entity_id`, `actor_user_id` and `event_at`.
- [ ] `alembic upgrade head` applied on a clean database.
- [ ] Downgrade to `0006_entity_master` verified.
- [ ] History or retained series for `company_mca_sync_states`.
- [ ] Check constraints for `office_type`, `sync_status`, `event_type`, date order and non-negative capital.
- [ ] Integer columns for member, director and share counts.
- [ ] Delete behaviour that protects statutory history.

---

## 3. Backend models, schemas and service

- [x] `CompanyProfile` in `backend/app/models/company_profile.py`.
- [x] `CompanyOfficeHistory` in `backend/app/models/company_office_history.py`.
- [x] `CompanyCapitalProfile` in `backend/app/models/company_capital_profile.py`.
- [x] `CompanyMcaSyncState` in `backend/app/models/company_mca_sync_state.py`.
- [x] `CompanyMasterHistory` in `backend/app/models/company_master_history.py`.
- [x] The five classes are imported in `backend/app/models/__init__.py` (`CompanyMasterHistory` is not in `__all__`).
- [x] Thirteen schemas in `backend/app/schemas/company_master.py` (upsert / create, read, comparison, review, history).
- [x] `backend/app/services/company_master_service.py` defines `MASTER_FIELDS` (25 fields), `compare_values`, `coerce_for_storage`, `record_history`, `record_edits`.
- [ ] Controlled-value enumerations in the schemas (other than review decisions).
- [ ] Validators for date order and capital consistency.
- [ ] Field registry held as versioned configuration.

---

## 4. Backend API

- [x] Router `backend/app/api/v1/company_master.py` declares eleven routes.
- [x] The router is included in `backend/app/api/router.py` with prefix `settings.api_prefix`.
- [x] `get_company_entity()` filters on `tenant_id` and rejects non-company entity types.
- [x] `COMPANY_TYPES` is `{"COMPANY", "SECTION_8", "FOREIGN_COMPANY"}`.
- [x] `require_company_admin()` guards the three PUT handlers and the two POST handlers.
- [x] Every `select()` in the router filters on `tenant_id`.
- [x] GET profile, capital profile and sync state raise 404 with a specific message when no row exists.
- [x] Profile and capital PUTs call `record_edits` before assigning values.
- [x] `load_snapshot()` returns `{}` for missing, invalid or non-object JSON.
- [x] `review_company_master` rejects unknown fields, missing MCA values and non-acceptable values with 400, and records every decision.
- [x] `list_company_master_history` bounds `limit` to 1–200.
- [ ] Partial update (PATCH) that leaves unspecified fields unchanged.
- [ ] Office-history list bounded by limit or pagination.
- [ ] Correction route for office-history entries.
- [ ] Unique-constraint violations mapped to 409.
- [ ] Permission codes replace the role check.
- [ ] Maker-checker approval for `ACCEPT_MCA`.
- [ ] Central audit record with request ID on every mutation.
- [ ] History written on sync-state changes.
- [ ] Namespaced history field names for capital-profile edits.
- [ ] MCA adapter writes the sync state; client-supplied snapshot withdrawn.

---

## 5. Frontend

- [x] `frontend/src/api/companyMaster.ts` exports eight functions, including `reviewCompanyMaster`, `listCompanyMasterHistory` and `upsertCompanyProfile`.
- [x] `frontend/src/App.tsx` routes `#entities/<id>/company-master` to `CompanyMasterPage` and `#entities/<id>/mca-comparison` to `McaDataComparisonPage`.
- [x] `CompanyMasterPage.tsx` uses `useTenantQuery`, shared `ui` primitives, three summary cards, group tables and an edit modal.
- [x] `McaDataComparisonPage.tsx` is wired (no `PendingScreen`) with filters, per-row and bulk decisions and CSV export.
- [x] `EntityDetailsPage.tsx` and `EntitiesPage.tsx` link non-`LLP` entities to both screens.
- [ ] Links limited to company-compatible entity types.
- [ ] Client functions and screens for capital profile, office history and sync state.
- [ ] Single-request (atomic) save of entity and profile edits.
- [ ] "Impact on filings" column and bank details.
- [ ] Permission-aware edit and review controls.
- [ ] `npx tsc --noEmit` and `npm run build` run clean.

---

## 6. Security and tenancy

- [x] All routes depend on `get_tenant_context` (authentication and tenant membership).
- [x] No schema accepts `tenant_id`, `entity_id` or an actor field in a request body.
- [x] MCA values reach master data only through an `ACCEPT_MCA` decision.
- [x] History actor fields come from `context.user`.
- [ ] HTTP-level tenant-isolation test for the eleven routes.
- [ ] HTTP-level authorization test for member versus administrator.
- [ ] Size limit and schema for `raw_snapshot_json`; restricted read access.
- [ ] Masking or field-level restriction for PAN, TAN and GSTIN.

---

## 7. Tests

- [x] `backend/tests/test_company_master_models.py` contains four model-construction tests.
- [x] `backend/tests/test_company_master_constants.py` contains two tests (on a local copy of the set).
- [x] `backend/tests/test_clients_workspace.py` contains eight company-master handler and service tests plus the entity-edit history test.
- [ ] Constants test imports `COMPANY_TYPES` from the router.
- [ ] HTTP API tests for the eleven routes.
- [ ] Tests for the profile, capital, office-history and sync-state handlers.
- [ ] Database tests for unique constraints.
- [ ] Frontend component tests for both pages.
- [ ] `python -m pytest` run for the module.
- [ ] `npm run test` run.

---

## 8. Documentation and acceptance

- [x] The spec folder contains the 12 standard documents and `BATCH_STATUS.md`.
- [x] Mock screens and prompts for Company Master and MCA Data Comparison are referenced in [README.md](README.md) and [FRONTEND.md](FRONTEND.md).
- [ ] Manual smoke script in [TESTING.md](TESTING.md) performed.
- [ ] Acceptance criteria in [ACCEPTANCE.md](ACCEPTANCE.md) demonstrated.
- [ ] Acceptance signed off.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
