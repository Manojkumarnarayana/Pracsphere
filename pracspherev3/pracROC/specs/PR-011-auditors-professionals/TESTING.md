# PR-011-auditors-professionals — TESTING.md

## 1. Purpose

This document records the tests that exist for PR-011, what they prove, what they leave uncovered, and the
tests that must exist before the batch can be accepted.

**Nothing was executed in this review.** The inventory was produced by reading the test files on 2026-10-03.
No statement here means a test passes, a migration applies or a build succeeds.

The original batch note listed four things to test:

- professional master tenant scope
- appointment links professional and entity
- certification links professional
- ADT-1 metadata is storable

The first three have a test. The fourth was never written.

---

## 2. Test inventory as built

### 2.1 `backend/tests/test_professional_models.py`

The only test file for this module. It imports the three model classes and constructs objects in memory. It
uses no database, no HTTP client and no fixture.

| Test | What it does | What it asserts |
|---|---|---|
| `test_professional_is_tenant_scoped` | builds `Professional(tenant_id=..., professional_type="CA", name="Example Auditor")` | `row.tenant_id == tenant_id` |
| `test_appointment_links_professional_and_entity` | builds `ProfessionalEntityAppointment(...)` with `appointment_type="STATUTORY_AUDITOR"` | `row.professional_id` and `row.entity_id` equal the values passed in |
| `test_certification_links_professional` | builds `ProfessionalCertification(...)` with `certification_code="AOC4"` | `row.professional_id` equals the value passed in |

Each test confirms that a constructor argument is readable back from the attribute. They would fail if a model
or column were renamed or removed. They do not prove tenant isolation, foreign-key behaviour, defaults,
validation or any API behaviour.

### 2.2 Tests that touch the module indirectly

| File | Test | Relevance |
|---|---|---|
| `backend/tests/test_api_contract_hardening.py` | `test_openapi_generation_succeeds`, `test_no_duplicate_method_path_pairs` | build the OpenAPI document for the whole application, which includes the eight professionals routes; no assertion names them |
| `backend/tests/test_foundation.py` and other application-level tests | import `app.main` | would fail on an import error in `professionals.py`; no assertion about its behaviour |

No other file under `backend/tests/` mentions "professional" (searched 2026-10-03). The sub-folders
`backend/tests/api`, `integration`, `security` and `unit` contain only `.gitkeep`.

### 2.3 Frontend and end-to-end

| File | Relevance |
|---|---|
| `frontend/src/App.test.tsx` | one test: the login screen renders when unauthenticated. Does not reach `#professionals` |
| `frontend/src/app/routes.test.tsx` | asserts every sidebar hash, including `#professionals`, resolves to a page other than the `DashboardPage` fallback; no render, and `#professionals/<id>` is not exercised |
| `frontend/e2e/pr053-critical-navigation.spec.ts` | visits sixteen hashes; `#professionals` is not among them |
| `frontend/e2e/pr053-shell-smoke.spec.ts` | application shell only |

There is no component test for `ProfessionalsPage` or `ProfessionalDetailsPage` and no test of
`frontend/src/api/professionals.ts`.

### 2.4 Audit scripts

The hardening audits read this module statically and report on it (PR-052 route inventory, PR-054 contract
inventory, PR-055 model inventory, PR-056 `AUTHORIZATION` info, PR-057 `UNBOUNDED_QUERY` and `PAGINATION`
medium, PR-058 `ERROR_STATE` low for the details page and `RAW_IDENTIFIER` low for the list page). An audit finding is evidence of a
source-level review, not a test of behaviour.

---

## 3. Coverage gaps

| Area | Covered | Gap |
|---|---|---|
| Model construction | Yes (3 tests) | defaults (`status`, `can_certify`) and nullable columns are not asserted |
| ADT-1 fields | No | `adt1_status`, `adt1_srn` never appear in a test (REQ-PRO-TEST-002) |
| Engagement period | No | `appointment_date`, `term_start`, `term_end`, `resignation_date` never appear in a test |
| Schemas | No | length limits, defaults and optional fields untested |
| API routes | No | none of the eight routes is called |
| Normalisation | No | upper-casing, lower-casing and trimming untested |
| Tenant isolation | No | no cross-tenant read, write or entity reference test |
| Authorization | No | `require_admin` untested |
| Error bodies | No | `404`, `400`, `403` bodies for this module untested |
| Migration | No | upgrade and downgrade untested |
| Frontend | No | no component, hook or route test |
| End to end | No | no flow reaches the screens |

---

## 4. Required tests for acceptance

All items in this section are `Planned`. File names are proposals; none exists.

### 4.1 Model and schema tests (extend `backend/tests/test_professional_models.py`)

- [ ] ADT-1 status and SRN are storable on an appointment (the missing test from the original note).
- [ ] Engagement dates and the resignation / vacancy fields are storable on an appointment.
- [ ] `ProfessionalCreate` rejects a `name` shorter than 2 or longer than 220 characters and over-length text fields.
- [ ] `ProfessionalCreate`, `ProfessionalAppointmentCreate` and `ProfessionalCertificationCreate` default `status` to `ACTIVE`; `can_certify` defaults to `true`.
- [ ] No request schema exposes `tenant_id`.

### 4.2 API tests (proposed `backend/tests/test_professionals_api.py`)

Use the `api_client` fixture from `backend/tests/conftest.py` with dependency overrides or a test database.

- [ ] `POST /professionals` returns `201` and upper-cases `professional_type`, `status`, `pan`; lower-cases `email`; trims `name`.
- [ ] `GET /professionals` returns rows ordered by name; `q` matches each of the five searched columns; `professional_type` and `status` filter.
- [ ] `GET /professionals/{id}` returns `404` with the standard error body for an unknown ID.
- [ ] `PATCH /professionals/{id}` changes only the supplied fields.
- [ ] `PATCH /professionals/{id}` with `name: null` is rejected with a `4xx`, not a `500` (fails today by design of the code; REQ-PRO-BE-012).
- [ ] `POST .../appointments` returns `201`, stores every field, and returns `400 Invalid entity` for an unknown entity.
- [ ] `GET .../appointments` orders by appointment date descending.
- [ ] `POST .../certifications` returns `201`; `GET .../certifications` orders by code.
- [ ] Every route returns `422` for a path ID that is not a UUID.

### 4.3 Tenant-isolation tests (proposed `backend/tests/test_professionals_tenant_isolation.py`)

- [ ] A professional of tenant A is absent from tenant B's list and returns `404` on read and update from tenant B.
- [ ] Appointments and certifications of tenant A's professional return `404` from tenant B on list and create.
- [ ] An appointment naming an entity of tenant B is rejected with `400` from tenant A.
- [ ] A request without `X-Tenant-ID` returns `400`; a non-member returns `403`.

### 4.4 Authorization tests

- [ ] A member whose role is not `owner` or `admin` receives `403` on each of the four mutating routes and `200` on the four reads.
- [ ] `owner`, `admin` and a superuser succeed on the mutating routes.
- [ ] A request without a token returns `401` on all eight routes.
- [ ] When permission codes are introduced, each code is tested for grant and denial (REQ-PRO-SEC-003).

### 4.5 Validation and rule tests (with the corresponding backend work)

- [ ] Values outside the controlled vocabularies are rejected.
- [ ] `term_end` before `term_start` is rejected.
- [ ] A duplicate membership number or FRN in the same tenant is rejected with `409`.
- [ ] An overlapping active appointment of a single-holder type for the same entity is rejected or flagged.
- [ ] Ending an appointment preserves the prior values in history and writes an audit record with the actor.

### 4.6 Migration tests

- [ ] `alembic upgrade head` on an empty database creates the three tables and seven indexes.
- [ ] `alembic downgrade` from `0011_auditors_professionals` to `0010_shareholders` removes them.
- [ ] `alembic heads` reports one head.

### 4.7 Frontend tests (vitest and Testing Library; proposed files beside the pages)

- [ ] `ProfessionalsPage` renders rows returned by a mocked `listProfessionals`, computes the three counters, and narrows the rows client-side by search text, type and status.
- [ ] Clicking a row name sets the hash to `#professionals/<id>`.
- [ ] Submitting the "Add Professional" modal calls `createProfessional` with the form values and navigates to the new record; a rejected call shows the error message.
- [ ] `ProfessionalDetailsPage` renders the master fields, both tables and both empty states.
- [ ] The list page shows the `QueryState` error alert when `listProfessionals` fails; the details page shows an error state when a request fails and a not-found state on `404` (neither exists on the details page today).
- [ ] `App` resolves `#professionals` and `#professionals/<uuid>` to the right components.
- [ ] Controls for mutations are hidden or disabled for users without permission (after REQ-PRO-FE-009).

### 4.8 End-to-end (Playwright)

- [ ] Sign in, open "Directors & KMP → Auditors & Professionals", create a professional, appoint it to an entity, add a certification capability, and see all three on the details page.

`frontend/playwright.config.ts` is an empty `defineConfig({})`; it needs a base URL and a web-server entry
before this can run.

---

## 5. Commands

Run from the repository root. Not executed in this review.

```bash
cd backend && python -m pytest tests/test_professional_models.py -q
cd backend && python -m pytest -q
cd backend && python -m alembic upgrade head
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
cd frontend && npm run test:e2e
```

`npm run test` starts `vitest` (jsdom environment, configured in `frontend/vitest.config.ts`); the Playwright
specs in `frontend/e2e/` are excluded from it and run through `npm run test:e2e`.

---

## 6. Manual smoke script

Derived from the validation steps in [BATCH_STATUS.md](BATCH_STATUS.md). The list page has an "Add Professional"
modal for step 3; steps 4 to 6 must be done through the API because the user interface has no appointment or
certification form.

1. Apply migrations and start the backend and the frontend (dev server port 5190, `frontend/vite.config.ts`).
2. Sign in as a tenant `owner` or `admin` and select an organisation that has at least one entity.
3. Add four professionals of different types (for example `STATUTORY_AUDITOR`, `COMPANY_SECRETARY`,
   `COST_ACCOUNTANT`, `CHARTERED_ACCOUNTANT`) through the "Add Professional" modal or `POST /api/v1/professionals`;
   expect `201` each and, from the modal, navigation to the new record.
4. `POST /api/v1/professionals/{id}/appointments` with an `entity_id` of the tenant, a term, `adt1_status`
   and `adt1_srn`; expect `201`.
5. Repeat step 4 with a random UUID as `entity_id`; expect `400 Invalid entity`.
6. `POST /api/v1/professionals/{id}/certifications` with a certification code; expect `201`.
7. Open `#professionals`: the four rows appear, the counters match, and search, the type filter and the status
   filter narrow the list.
8. Click a row: the details page shows the master fields, the appointment with ADT-1 status and SRN, and the
   certification capability.
9. Sign in as a member with a role other than `owner` / `admin`: the two screens load; repeating step 3
   returns `403` (the modal shows "Could not add the professional...").
10. Switch to a second organisation: the list (keyed by tenant through `useTenantQuery`) must not contain the
    first organisation's professionals; an open details page keeps the previous record until it is re-mounted.
11. Stop the backend and reload each screen: the list page should show the `QueryState` error alert; the details
    page has no error state and stays on its loading skeleton.

```bash
curl -X POST "$API/api/v1/professionals" \
  -H "Authorization: Bearer $TOKEN" -H "X-Tenant-ID: $TENANT" -H "Content-Type: application/json" \
  -d '{"professional_type":"CA","name":"Example Auditor","firm_name":"Example and Associates"}'
```

`$API` is the backend base URL. The frontend defaults to `http://127.0.0.1:8010` unless `VITE_API_BASE_URL`
is set (`frontend/src/api/client.ts`); use the address the backend was actually started on.

---

## 7. Test data needs

- Two tenants, each with one `owner`, one `admin` and one member with another role; one superuser.
- At least one entity per tenant (company) and, for the LLP case, one LLP entity.
- Professionals of each type the "Add Professional" form offers (`PROFESSIONAL_TYPES` in `ProfessionalsPage.tsx`:
  `STATUTORY_AUDITOR`, `INTERNAL_AUDITOR`, `SECRETARIAL_AUDITOR`, `COST_AUDITOR`, `COMPANY_SECRETARY`,
  `CHARTERED_ACCOUNTANT`, `COST_ACCOUNTANT`, `ADVOCATE`, `VALUER`), one of them inactive.
- Two professionals sharing a firm name and FRN, to exercise the firm gap.
- Appointments: one active with a full term, one ended with a resignation date and vacancy reason, one with
  ADT-1 status and SRN, one with no dates (to observe ordering of null dates).
- Certification capabilities: one with `can_certify` true and one false.
- Identifiers must be obviously synthetic. Do not use a real person's PAN, membership number or FRN in
  fixtures or seed data.

There is no seed script for this module; `backend/scripts/seed.py` is a placeholder.

Related: [docs/testing/strategy.md](../../docs/testing/strategy.md),
[docs/testing/backend.md](../../docs/testing/backend.md).
