# PR-034-public-documents — ACCEPTANCE.md

## 1. Purpose

Acceptance criteria for the Public Documents batch. Each criterion is observable and testable. Acceptance is a
human sign-off after the verification commands have been run and evidence captured; this document records the
criteria only. The original batch note's criteria (request creation, entity link, type/category, external
reference, lifecycle, fee, download reference, errors, history, dashboard/details UI, migration) are preserved
and expanded below.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Static review performed 2026-10-03 against the working tree. No commands were executed; no evidence captured.

---

## 3. Dependencies

Acceptance of PR-034 presupposes:

- PR-001-foundation, PR-002-authentication, PR-003-tenancy accepted (app boot, JWT, `X-Tenant-ID`).
- PR-006-entity-master: an entity exists in the test tenant to link.
- PR-033-mca-integration: migration `0033_mca_integration` applied; optionally one `mca_sync_jobs` row.
- Database at revision `0034_public_documents` or later.
- A single Alembic head. As of 2026-10-03 the nine `0052_*` revisions that revise `0051_release_acceptance` are
  joined by the merge revision `0053_mockscreen_merge` (see `MIGRATION.md` §2); confirm with `alembic heads`.

---

## 4. Acceptance criteria

### 4.1 Data and migration

- [ ] `alembic upgrade head` from `0033_mca_integration` creates `public_documents` and `public_document_history`
      with the columns in `DATABASE.md`.
- [ ] Indexes `ix_public_documents_tenant_id`, `ix_public_documents_entity_id`, `ix_public_documents_mca_sync_job_id`,
      `ix_public_documents_status`, `ix_public_document_history_tenant_id`, `ix_public_document_history_document_id` exist.
- [ ] `alembic downgrade -1` from `0034_public_documents` drops both tables and leaves `0033_mca_integration` as the current revision.
- [ ] Server defaults apply when columns are omitted: `source=MANUAL`, `status=DISCOVERED`,
      `payment_status=NOT_REQUIRED`, `currency=INR`.

### 4.2 API — create and read

- [ ] `POST /api/v1/public-documents` with `document_category`, `document_type`, `document_name` returns 201 and a
      body containing `id`, upper-cased `document_category` / `document_type` / `source` / `status`.
- [ ] The same POST produces exactly one `public_document_history` row with `event_type=PUBLIC_DOCUMENT_CREATED`
      and `to_status` equal to the stored status.
- [ ] POST with `entity_id` of the caller's tenant succeeds; POST with an `entity_id` of another tenant returns 400
      `Invalid entity`.
- [ ] POST with `mca_sync_job_id` of another tenant returns 400 `Invalid MCA sync job`.
- [ ] POST with `entity_id` ≠ sync job's `entity_id` returns 400 `MCA sync job belongs to a different entity`.
- [ ] POST with `document_name` shorter than 2 characters returns 422 with `detail` list and
      `error.code=validation_error`; the rejected value is not echoed.
- [ ] `GET /api/v1/public-documents` returns the created row first (ordering by `created_at DESC`).
- [ ] `GET /api/v1/public-documents?q=<fragment of document_name>` returns the row; `?status=discovered` (lower case)
      also matches because the filter is upper-cased.
- [ ] `GET /api/v1/public-documents/{id}` returns 200 for the tenant's row and 404 `Public document not found` for
      a random UUID and for another tenant's row.

### 4.3 API — update and history

- [ ] `PATCH /api/v1/public-documents/{id}` with `{"status":"requested","requested_at":"<iso>"}` returns 200 with
      `status=REQUESTED` and writes a `STATUS_CHANGED` history row (`from_status=DISCOVERED`, `to_status=REQUESTED`).
- [ ] PATCH that changes only `notes` writes **no** history row (documented as-built behaviour; see Known Gaps).
- [ ] `GET /api/v1/public-documents/{id}/history` returns rows newest first and includes both automatic rows.
- [ ] `POST /api/v1/public-documents/{id}/history` with `{"event_type":"payment_confirmed"}` returns 201 with
      `event_type=PAYMENT_CONFIRMED` and `public_document_id={id}`.
- [ ] History routes return 404 for a document id outside the tenant.

### 4.4 Authorization and tenancy

- [ ] Requests without `Authorization` return 401; without `X-Tenant-ID` return 400; with an unknown tenant 404;
      with a non-member tenant 403.
- [ ] A user whose membership role is `member` (or any role other than `owner` / `admin`) receives 403
      `Public document administration permission required` on POST, PATCH and POST-history, but 200 on GETs.
- [ ] A superuser without membership can read and mutate (documented platform behaviour).
- [ ] Rows created in tenant A are not visible in tenant B via list, get, or history routes.

### 4.5 Frontend

- [ ] Sidebar "MCA Intelligence → Public Documents" navigates to `#public-documents` and renders the dashboard
      with cards "Documents", "Available", "Downloaded", "Failed".
- [ ] Searching in the dashboard re-queries with `q` and the table updates.
- [ ] Clicking a document name navigates to `#public-documents/<id>` and the details page shows the document's
      fields and the Activity History table.
- [ ] Unknown document id: the page shows "Loading public document..." indefinitely (as-built; record as a known
      gap, not a pass).
- [ ] `npx tsc --noEmit` and `npm run build` complete in `frontend/`.

### 4.6 Tests

- [ ] `python -m pytest tests/test_public_document_models.py -q` passes (3 tests).
- [ ] API / tenant-isolation / authorization tests listed in `TESTING.md` section 4 exist and pass (currently Planned).

---

## 5. Required verification commands

```bash
# backend (from the backend folder)
python -m alembic heads
python -m alembic upgrade head
python -m pytest tests/test_public_document_models.py -q
python -m pytest tests -q -k public_document

# frontend (from the frontend folder)
npx tsc --noEmit
npm run build
npm run test
```

```http
POST /api/v1/public-documents HTTP/1.1
Authorization: Bearer <token>
X-Tenant-ID: <tenant uuid>
Content-Type: application/json

{"document_category":"annual_filing","document_type":"aoc4","document_name":"AOC-4 FY 2024-25","form_code":"aoc-4","mca_reference":"AA1234567"}
```

Expected: `201`, body `status: "DISCOVERED"`, `document_category: "ANNUAL_FILING"`, `form_code: "AOC-4"`.

---

## 6. Evidence to capture

- Alembic output for `upgrade head` and `downgrade -1` / re-upgrade.
- `\d public_documents` and `\d public_document_history` from `psql` showing columns, FKs and indexes.
- HTTP transcripts (request + response with `X-Request-ID`) for each criterion in 4.2–4.4, including the 400 / 403 /
  404 / 422 cases.
- Screenshots of `#public-documents` and `#public-documents/<id>` at desktop width and at 375 px.
- `pytest` summary line and `tsc` / `build` console output.
- Commit hash of the working tree reviewed.

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Product owner | | | |
| Backend reviewer | | | |
| Frontend reviewer | | | |
| Security reviewer | | | |
| QA | | | |
