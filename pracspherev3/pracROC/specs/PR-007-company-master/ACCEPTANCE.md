# PR-007-company-master — ACCEPTANCE.md

## 1. Purpose

This document defines what must be observed before PR-007 Company Master is accepted. Acceptance is a human sign-off after the criteria below have been demonstrated on a running system. This file records criteria, not results.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

No criterion below has been executed or demonstrated in the static review of 2026-10-03. Several criteria cannot pass until the gaps listed in [README.md](README.md) are closed; those are marked `(requires planned work)`.

---

## 3. Dependencies

Acceptance of PR-007 presumes accepted and running:

- PR-001 Foundation (API skeleton, error envelope, database, migrations)
- PR-002 Authentication (login, bearer token)
- PR-003 Tenancy (`X-Tenant-ID`, tenant membership)
- PR-006 Entity Master (a `COMPANY` entity and an `LLP` entity must exist in the test tenant)

---

## 4. Acceptance criteria

### 4.1 Storage

- [ ] Migration `0007_company_master` applies on a database at `0006_entity_master` and creates `company_profiles`, `company_office_history`, `company_capital_profiles` and `company_mca_sync_states`.
- [ ] Migration `0052_clients_workspace` creates `company_master_history` with its four indexes.
- [ ] `alembic downgrade` to `0006_entity_master` removes the four `0007` tables and leaves `entities` intact.
- [ ] A second profile row for the same `(tenant_id, entity_id)` is rejected by `uq_company_profiles_tenant_entity`; the same holds for the capital profile and the sync state.

### 4.2 Company profile and classification

- [ ] `PUT /api/v1/entities/{entity_id}/company-profile` as an administrator creates the profile and returns 200 with `id` and `entity_id`.
- [ ] A second PUT updates the same row (same `id`) and writes one `EDIT` history row per changed field with the actor's name.
- [ ] `GET …/company-profile` returns the stored category, class, sub-category, listing status and the four classification flags.
- [ ] `GET …/company-profile` before any PUT returns 404 with detail `Company profile not found`.

### 4.3 Registered-office history

- [ ] `POST …/company-office-history` returns 201 and stores `office_type` in upper case.
- [ ] `GET …/company-office-history` returns the entries ordered by `effective_from` descending.
- [ ] A body without `line1`, `city`, `state` or `postal_code` is rejected with 422.
- [ ] An entry whose `effective_to` precedes `effective_from` is rejected. `(requires planned work)`

### 4.4 Capital profile

- [ ] `PUT …/company-capital-profile` stores authorised, issued, subscribed and paid-up capital and returns them without loss of precision (two decimal places), with `EDIT` history for changed fields.
- [ ] `GET …/company-capital-profile` before any PUT returns 404 with detail `Company capital profile not found`.

### 4.5 MCA sync state, comparison and review

- [ ] `GET …/company-master-comparison` for a company with no sync state returns `sync_status` `NOT_SYNCED` and 25 fields.
- [ ] With a snapshot containing the company's legal name in different case and a different authorised capital, the comparison reports `legal_name` as `MATCH` and `authorised_capital` as `DIFFERENT` with `can_accept` true.
- [ ] A snapshot that is invalid JSON or a JSON array yields 200 and no MCA values.
- [ ] Storing a sync state does not change any column of `entities`, `company_profiles` or `company_capital_profiles`.
- [ ] `POST …/company-master-review` with `ACCEPT_MCA` updates the internal value, returns the field as `MATCH`, and writes an `ACCEPT_MCA` history row.
- [ ] `KEEP_INTERNAL` and `FLAG_FOR_REVIEW` leave master data unchanged and are shown as the reviewer decision until MCA reports a different value.
- [ ] `ACCEPT_MCA` on `registered_office`, on a matching field, or on a field with no MCA value returns 400 and stores nothing.
- [ ] `GET …/company-master-history?limit=25` returns at most 25 rows, newest first.
- [ ] Accepting an MCA value for a critical field requires a second approver. `(requires planned work)`
- [ ] Sync-state changes are recorded in history and earlier snapshots are retained. `(requires planned work)`

### 4.6 Tenancy and authorization

- [ ] Every route returns 401 without a bearer token and 400 without `X-Tenant-ID`.
- [ ] A user of tenant B requesting tenant A's entity through any of the eleven routes receives 404 `Entity not found`.
- [ ] Every route called for an `LLP` entity returns 400 `Entity is not a company-compatible type`.
- [ ] A member whose role is not `owner` or `admin` receives 403 on each PUT and POST and 200 on each GET.
- [ ] Each mutation produces a central audit record with request ID. `(requires planned work)`

### 4.7 Frontend

- [ ] The entity overview of a `COMPANY` entity links "Master Data" to `#entities/<id>/company-master` and shows "MCA Comparison"; the overview of an `LLP` entity links to the LLP master and has no comparison link.
- [ ] `#entities/<id>/company-master` shows the summary cards, one table per field group, MCA differences and recent change history.
- [ ] "Edit Company Master" saves entity and profile fields and the change appears in Recent Change History.
- [ ] `#entities/<id>/mca-comparison` filters by difference type, group and review status, and records accept, keep and flag decisions.
- [ ] A failed request is shown as an error state.
- [ ] An authorised user can edit the capital profile and add an office entry from the UI. `(requires planned work)`
- [ ] Edit and review controls are hidden or disabled for members without permission. `(requires planned work)`

---

## 5. Required verification commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m pytest tests/test_company_master_models.py tests/test_company_master_constants.py tests/test_clients_workspace.py -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

None of these commands was run in this review.

---

## 6. Evidence to capture

- Output of the migration upgrade and downgrade.
- Pytest output for the company-master tests, including the API and tenant-isolation tests once written.
- Request and response pairs for each of the eleven routes (success and each error case in section 4).
- Screenshots of both pages: populated, unsynced, after a review decision, and for a non-administrator.
- The history rows produced by one profile change, one capital change and one accepted MCA value.

---

## 7. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Product owner | | | |
| Compliance lead (CS) | | | |
| Engineering lead | | | |
| QA | | | |
| Security reviewer | | | |
