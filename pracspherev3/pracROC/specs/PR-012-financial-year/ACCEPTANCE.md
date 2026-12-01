# PR-012-financial-year — ACCEPTANCE.md

## 1. Purpose

This document defines what must be observed before the financial-year workspace batch is accepted.
Acceptance is a human sign-off after the criteria below have been checked on a running system. The
static review of 2026-10-03 executed nothing, so every box is open.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Reasons recorded by the static review (detail in [README.md](README.md), "Known Gaps"):

- Close and reopen do not exist as operations; nothing locks a closed year.
- No audit trail or history for status, current-year or readiness changes.
- Snapshots and carry-forward (master plan) are not built.
- Several client mistakes reach the database unvalidated and, by static reading, return 500.
- The two screens are read-only; a financial year can be created only through the API.
- Tests cover model construction and one direct call of the tenant-wide list handler; no HTTP-level test.

---

## 3. Dependencies

| Dependency | Needed for |
| --- | --- |
| [PR-001-foundation](../PR-001-foundation/README.md) | application start, error envelope, request ID |
| [PR-002-authentication](../PR-002-authentication/README.md) | a user who can sign in and obtain an access token |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | a tenant and the `X-Tenant-ID` context |
| [PR-004-users-access](../PR-004-users-access/README.md) | memberships with roles `owner` / `admin` and one non-privileged role |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | at least one entity per test tenant |
| Migrations up to `0012_financial_year` | the two tables |

---

## 4. Acceptance Criteria

The first nine boxes are the criteria of the original batch stub, kept verbatim in meaning.

### 4.1 Original batch criteria

- [ ] A financial year can be created for an entity (`POST /api/v1/entities/{entity_id}/financial-years` returns 201 and the row is listed).
- [ ] The current financial year can be marked, and marking another year current leaves exactly one current row for the entity.
- [ ] A financial year can be closed and reopened.
- [ ] The AGM due date can be stored and read back.
- [ ] Annual-filing readiness can be stored and read back.
- [ ] The Financial Years list screen exists and shows the entity's years.
- [ ] The Financial Year Workspace screen exists and shows the year and its readiness.
- [ ] The migration applies cleanly on a database at `0011_auditors_professionals`.
- [ ] The tests run and pass.

### 4.2 Financial-year master

- [ ] Creating a year also creates one `financial_year_readiness` row with the default statuses.
- [ ] The list is ordered by `start_date` descending.
- [ ] `GET /api/v1/financial-years` returns only the tenant's years and honours the `is_current` and `status` filters.
- [ ] A second year with the same `fy_label` for the same entity is rejected with 409, not 500.
- [ ] `end_date` on or before `start_date` is rejected with 422.
- [ ] An overlapping period for the same entity is rejected.
- [ ] `prior_financial_year_id` pointing at another entity's or another tenant's year is rejected.
- [ ] `PATCH` with an explicit `null` for a required field is rejected with 422.
- [ ] `PATCH` changes only the fields sent.

### 4.3 Locking (close / reopen)

- [ ] Only the defined status values are accepted.
- [ ] Close records actor, time and reason.
- [ ] Reopen requires a reason and a second approver.
- [ ] A closed year rejects edits to its fields and readiness.
- [ ] A closed year rejects new or changed annual data in at least: documents, annual filing, financial statements, XBRL.
- [ ] Each transition appears in the year's history.

### 4.4 Readiness, snapshots and carry-forward

- [ ] `PUT …/readiness` does not reset fields that were not sent.
- [ ] Readiness values outside the defined vocabulary are rejected.
- [ ] Readiness reflects the state of downstream modules, or shows which values are manual.
- [ ] Closing a year stores a snapshot that cannot be changed afterwards.
- [ ] Creating the next year carries forward the defined opening data and links the prior year.
- [ ] AGM and annual-filing due dates are produced by compliance rules, with any manual override recorded.

### 4.5 Tenancy and authorization

- [ ] A request without `Authorization` returns 401 on all seven routes.
- [ ] A request without `X-Tenant-ID` returns 400; a non-member returns 403.
- [ ] A member of tenant B receives 404 for tenant A's entity, year and readiness on every route.
- [ ] A non-privileged member can read but receives 403 on `POST`, `PATCH` and `PUT`.
- [ ] No response body contains another tenant's data or a `tenant_id` field.

### 4.6 Audit

- [ ] Create, update, status change and current-year switch each leave an audit record with actor and before / after values.
- [ ] Readiness changes leave an audit record.

### 4.7 Frontend

- [ ] `#entities/<entity id>/financial-years` renders the list for the active tenant.
- [ ] `#financial-years/<financial year id>` renders the workspace with all nine readiness values.
- [ ] Both screens show a loading state, an empty state and an error state with a retry.
- [ ] Permitted users can create, edit, close and reopen from the UI; other users do not see those actions.
- [ ] Dates are formatted, the prior year is shown by label, and no raw UUID is displayed.
- [ ] Both screens follow root `DESIGN.md` and remain usable at 1280 px and at tablet width.

### 4.8 Migration and tests

- [ ] `alembic upgrade head` reaches a single head with the two tables, two unique constraints and four indexes present.
- [ ] `alembic downgrade -1` from `0012_financial_year` removes both tables (run only where no later revision is applied).
- [ ] API, tenant-isolation, authorization and validation tests exist and pass.
- [ ] `npx tsc --noEmit`, `npm run build` and `npm run test` complete without error.

---

## 5. Required Verification Commands

Run by the team on a development machine. None of these was run in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m pytest tests/test_financial_year_models.py -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

API smoke check (replace the placeholders with real values from the test tenant):

```bash
curl -s -X POST "http://127.0.0.1:8010/api/v1/entities/$ENTITY_ID/financial-years" \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "X-Tenant-ID: $TENANT_ID" \
  -H "Content-Type: application/json" \
  -d '{"fy_label":"2025-26","start_date":"2025-04-01","end_date":"2026-03-31","is_current":true}'
```

The base URL `http://127.0.0.1:8010` is the default in `frontend/src/api/client.ts`
(`VITE_API_BASE_URL`); use the address the backend is actually started on.

---

## 6. Evidence to Capture

- Output of `alembic heads` and `alembic upgrade head`.
- `\d entity_financial_years` and `\d financial_year_readiness` from `psql`.
- Pytest output for the model tests and for the API tests once they exist.
- Request and response pairs for: create, duplicate label, switch current year, patch, readiness get and put, cross-tenant read, non-privileged write.
- Screenshots of both screens (with data, empty, error) in light theme at desktop width.
- Audit or history rows produced by a close and a reopen, once built.

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Product owner | | | |
| Compliance lead (CS / CA) | | | |
| Backend lead | | | |
| Frontend lead | | | |
| QA lead | | | |
| Security reviewer | | | |
