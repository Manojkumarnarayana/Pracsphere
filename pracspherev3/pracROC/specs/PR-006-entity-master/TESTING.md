# PR-006-entity-master — TESTING.md

## 1. Purpose

This document lists the tests that exist for the entity master, what each one asserts, what is not
covered and which tests are required before acceptance. **Nothing was executed in this review**; the
inventory comes from reading the test files on 2026-10-03, and no statement here means a test passes.

The batch was asked to test: entity is tenant scoped, client link exists, address links to entity,
registration links to entity, FY settings link to entity, entity code formatting.

---

## 2. Test Inventory As Built

### 2.1 `backend/tests/test_entity_models.py`

| Test function | What it asserts |
| --- | --- |
| `test_entity_is_tenant_scoped` | an `Entity` constructed with a `tenant_id` exposes that `tenant_id` |
| `test_entity_can_link_client` | an `Entity` constructed with a `client_id` exposes that `client_id` |
| `test_address_links_to_entity` | an `EntityAddress` constructed with an `entity_id` exposes it |
| `test_registration_links_to_entity` | an `EntityRegistration` (type `PAN`) constructed with an `entity_id` exposes it |
| `test_financial_year_setting_links_to_entity` | an `EntityFinancialYearSetting` constructed with an `entity_id` exposes it |

These are in-memory constructor tests. They use no database session and no HTTP request, so they prove
that the model classes import and accept the attributes, not that queries are tenant scoped.

### 2.2 `backend/tests/test_entity_service.py`

| Test function | What it asserts |
| --- | --- |
| `test_entity_code_format` | the expression `f"ENT-{12:05d}"` equals `ENT-00012` |

The test does not import or call `next_entity_code`; it checks the format string only.

### 2.3 Related tests in other batches

| File | Test | Relevance |
| --- | --- | --- |
| `backend/tests/test_clients_workspace.py` | `test_update_entity_audits_only_the_fields_that_changed` | calls `update_entity` directly with a fake session; asserts only the changed GSTIN (not the PAN that is equal after upper-casing) produces a `CompanyMasterHistory` row with `event_type` `EDIT`, the caller's tenant and actor name, and that the entity value is updated |
| `backend/tests/test_clients_workspace.py` | `test_entity_overview_summarises_people_and_signatories` | calls `get_entity_overview` with a fake session; asserts the director / KMP / shareholder counts, the order and `kind` of `key_people`, the DSC holder, and that every statement carries the caller's tenant id as a parameter |
| `backend/tests/test_integration_hardening.py` | `test_critical_backend_modules_exist` | asserts `backend/app/api/v1/entities.py` exists |
| `backend/tests/test_cross_module_reference_conventions.py` | `test_entity_reference_is_present_in_key_models` | asserts selected downstream model files contain `entity_id` |
| `frontend/e2e/pr053-critical-navigation.spec.ts` | `loads #entities` | opens `/#entities`, expects a visible body without the text "Application error" |
| `frontend/src/app/routes.test.tsx` | `resolves every sidebar destination to its own page` | Vitest; the sidebar hashes `#entities` and `#entities/new` resolve to a page other than the `DashboardPage` fallback (route table only; nothing is rendered) |

`backend/tests/conftest.py` provides an `api_client` fixture (`TestClient(app, raise_server_exceptions=False)`
with dependency-override clean-up) that the planned API tests can use. The sub-folders `backend/tests/api`,
`integration` and `security` are empty. There is no component test for the entity pages; the `#entities/<id>`
and `#entities/<id>/mca-comparison` patterns are not asserted by `routes.test.tsx`.

---

## 3. Coverage Gaps

1. No test sends an HTTP request to any of the eleven routes. Only `update_entity` and
   `get_entity_overview` are exercised, as direct function calls against a fake session.
2. No test proves tenant isolation at query level (the model tests only read back a constructor argument).
3. No test covers `require_entity_admin`, `validate_client` or `get_entity_or_404`.
4. `next_entity_code` is untested, including its behaviour for a second tenant and under concurrency.
5. No test covers case normalisation, the primary-address rule or the financial-year upsert.
6. No test covers the 422 paths or the known 500 paths (`null` in `PATCH`, unknown manager, duplicate code).
7. No migration test (upgrade / downgrade of `0006_entity_master`).
8. No component or end-to-end test for `EntitiesPage`, `AddEntityPage` or `EntityDetailsPage` beyond the
   navigation smoke entry.

---

## 4. Required Tests for Acceptance

All items below are **Planned**; file names are proposals.

### 4.1 API (`backend/tests/test_entities_api.py`)

- Create returns 201, `ENT-00001`, upper-cased identifiers and a default financial-year settings row.
- Second create in the same tenant returns `ENT-00002`; first create in another tenant returns `ENT-00001`.
- List supports `q`, `entity_type`, `status`, `client_id` and orders by legal name.
- Detail returns the 28 detail fields; unknown id returns 404.
- Patch applies only supplied fields; `client_id: null` unlinks; `entity_code` cannot be changed; each
  changed field produces one `company_master_history` row (extends the existing fake-session test).
- Overview returns 404 for an unknown entity and excludes inactive appointments and memberships.
- Address create / list; second primary address clears the first.
- Registration create / list with upper-casing.
- Financial-year settings get, put (update in place), 404 when the row is missing.

### 4.2 Tenant isolation (`backend/tests/test_entities_tenant_isolation.py`)

- Entity of tenant A is 404 for tenant B on all nine `{entity_id}` routes.
- List for tenant B never contains tenant A rows, with and without filters.
- `client_id` of tenant A in a tenant B create or patch returns 400.
- `assigned_manager_id` of a non-member is rejected (after the fix).
- Missing `X-Tenant-ID` gives 400; non-member gives 403.

### 4.3 Authorization

- Plain member: 200 on every `GET`, 403 on every `POST`, `PATCH`, `PUT`.
- `owner`, `admin` and superuser: mutations allowed.
- No token: 401 on every route.

### 4.4 Validation

- `legal_name` shorter than 2 characters, over-long fields, month 13, day 32 give 422.
- After the fixes: unknown `entity_type` / `status`, malformed CIN / PAN, `null` for required fields in
  `PATCH`, duplicate CIN in a tenant, duplicate entity code (409).
- Duplicate entities (covered): `backend/tests/test_clients_workspace.py` (CIN ignoring case/space,
  "Willfine Innovations Pvt Ltd" and suffix-less "Willfine Innovations" vs "WILLFINE INNOVATIONS
  PRIVATE LIMITED", PAN/GSTIN/registration number, every clashing field listed, no rows added on 409, editing Willfine itself saves, ACCEPT_MCA
  cannot copy another entity's PAN); `frontend/src/pages/entities/components/duplicates.test.tsx`
  (matching rules, 409 parsing, inline message and link); migration text pinned in
  `test_database_integrity_hardening.py`.

### 4.5 Audit

- Update: covered at function level by `test_update_entity_audits_only_the_fields_that_changed` (Built).
- Create, address, registration and settings changes write a history record (Planned, after the feature
  is built).

### 4.6 Frontend

- Vitest component tests: list renders rows and applies the client-side filters; add form submits the
  expected payload and navigates; detail renders the master-data card, the overview people / DSC cards and
  hides MCA Comparison for an LLP; each page shows the `QueryState` error alert.
- Playwright: create an entity through `#entities/new` and land on `#entities/<id>`.

### 4.7 Migration

- Upgrade from `0005_client_management` to `0006_entity_master` and downgrade back on a scratch database.

---

## 5. Commands

Run by the team, not in this review:

```bash
cd backend && python -m pytest tests/test_entity_models.py tests/test_entity_service.py -q
cd backend && python -m pytest tests/test_clients_workspace.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
cd frontend && npm run test:e2e
```

---

## 6. Manual Smoke Script

Derived from [BATCH_STATUS.md](BATCH_STATUS.md).

1. Apply migrations (`cd backend && python -m alembic upgrade head`) and start the backend.
2. Start the frontend dev server (port 5190) and sign in as a tenant owner or admin.
3. Create a client if none exists (`#clients/new`).
4. Open `#entities/new`, enter a legal name, choose a type, save. Expect navigation to `#entities/<id>`.
5. Confirm the detail page shows the legal name, status tag, the Company / LLP Information card and empty
   Key People and DSC cards.
6. Through the API, add an address with `is_primary: true` and a registration, then list them through the
   API (no screen shows them).
7. Open `#entities`, search by part of the name, filter by type and status, open the row.
8. Sign in as a plain member: the list and detail load; saving the add form is refused (403) and the page
   shows "You do not have permission to add entities."
9. Switch to a second organisation: the entity must not appear in the list, and its `#entities/<id>` URL
   must not load data.
10. Open `#entities/<id>/mca-comparison` for a company: the comparison screen loads (empty until a PR-007
    MCA snapshot exists); for an LLP the API returns 400 and the screen shows its error state.
11. As an admin, change the PAN of a company through the API (`PATCH`) and confirm a row in
    `GET /api/v1/entities/{id}/company-master-history`.

---

## 7. Test Data Needs

- Two tenants; in each an owner or admin, a plain member and one client.
- One superuser without membership.
- One entity per type (`COMPANY`, `LLP`, `FOREIGN_COMPANY`, `SECTION_8`, `OTHER`) with illustrative,
  clearly fictitious identifiers (for example CIN `U00000TG2020PTC000000`, PAN `AAAAA0000A`).
- An entity with two addresses and two registrations.
- No real client or MCA data in fixtures.
