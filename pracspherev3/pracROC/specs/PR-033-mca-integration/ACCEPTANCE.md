# PR-033-mca-integration — ACCEPTANCE.md

## 1. Purpose

Observable criteria a reviewer must confirm before PR-033 is accepted, the commands that produce the evidence, and the sign-off record. Acceptance is a human decision; this document records the criteria only. The static review of 2026-10-03 executed nothing.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

| Check | Result on 2026-10-03 |
| --- | --- |
| Source files present and read | Yes — models, migration, schemas, router, pages, API client, tests |
| Runtime verification (`alembic`, `pytest`, `tsc`, build) | Not executed |
| Sign-off | None recorded |

---

## 3. Dependencies that must already be accepted

- PR-001 foundation (error body, `TimestampMixin`), PR-002 authentication, PR-003 tenancy (`X-Tenant-ID`, `tenants`), PR-006 entity master (`entities`).
- Alembic head before this batch must be `0032_fixed_assets`.

---

## 4. Acceptance criteria

### 4.1 Database and migration

- [ ] `alembic upgrade head` on a database at `0032_fixed_assets` creates `mca_connections`, `mca_sync_jobs`, `mca_snapshots`, `mca_sync_history` with the columns in [DATABASE.md](DATABASE.md).
- [ ] The eight indexes `ix_mca_connections_tenant_id`, `ix_mca_sync_jobs_tenant_id`, `ix_mca_sync_jobs_connection_id`, `ix_mca_sync_jobs_entity_id`, `ix_mca_snapshots_tenant_id`, `ix_mca_snapshots_sync_job_id`, `ix_mca_sync_history_tenant_id`, `ix_mca_sync_history_sync_job_id` exist.
- [ ] `alembic downgrade -1` drops the four tables in dependency order and leaves `0032_fixed_assets` as head (after PR-034 has been downgraded, because `public_documents.mca_sync_job_id` references `mca_sync_jobs`).
- [ ] No column in `mca_connections` stores a password, API key, token or OTP secret.

### 4.2 Connections API

- [ ] `POST /api/v1/mca/connections` as an `owner`/`admin` returns 201 with `environment` and `connection_type` upper-cased and `external_account_reference` / `configuration_reference` rendered as `********` when set.
- [ ] The same call as a `member` returns 403 with `detail` "MCA integration administration permission required".
- [ ] `GET /api/v1/mca/connections?active=true` returns only active connections of the caller's tenant, ordered by `provider_name`; connections of another tenant are absent.
- [ ] `PATCH /api/v1/mca/connections/{id}` with `{"configuration_reference": "********", "active": null, "account_label": "Renamed"}` renames the label and leaves the reference and `active` unchanged.
- [ ] `PATCH` on a connection id of another tenant returns 404 "MCA connection not found".

### 4.3 Sync-job API

- [ ] `POST /api/v1/mca/sync-jobs` with a valid `entity_id` and `connection_id` returns 201 with `status` `PENDING` and exactly one history row `SYNC_JOB_CREATED` with `to_status` `PENDING`.
- [ ] `POST` with a `connection_id` of another tenant returns 400 "Invalid MCA connection"; with an `entity_id` of another tenant returns 400 "Invalid entity".
- [ ] `PATCH /api/v1/mca/sync-jobs/{id}` with `{"status": "completed", "completed_at": "..."}` stores `COMPLETED` and appends `SYNC_STATUS_CHANGED` (`from_status` `PENDING`, `to_status` `COMPLETED`); a second PATCH with the same status appends nothing.
- [ ] `GET /api/v1/mca/sync-jobs?status=completed&sync_type=master_data` filters case-insensitively and returns newest first.
- [ ] `GET`, `PATCH`, `/snapshots`, `/history` on a job id of another tenant return 404 "MCA sync job not found".

### 4.4 Snapshots and history

- [ ] `POST /api/v1/mca/sync-jobs/{id}/snapshots` returns 201 with `snapshot_type` and `parsed_status` upper-cased and `sync_job_id` equal to the path id; `GET …/snapshots` lists it newest first.
- [ ] No route exists to update or delete a snapshot or a history row (OpenAPI shows only `GET` and `POST`).
- [ ] `POST /api/v1/mca/sync-jobs/{id}/history` by an admin appends a row with upper-cased `event_type`, `from_status`, `to_status`.

### 4.5 Frontend

- [ ] `#mca-integration` renders the dashboard with the four statistic cards and both tables populated from the API; clicking a sync-type cell navigates to `#mca-integration/<id>`.
- [ ] `#mca-integration/<id>` renders job details, snapshots and activity history for a job of the active tenant.
- [ ] Sidebar shows "MCA Integration" under Integrations and the MCA Intelligence entries; the intelligence dashboard and company lookup show stored sync data and say that no live MCA call is made.
- [ ] `npx tsc --noEmit` and `npm run build` complete without errors in `frontend/`.

### 4.6 Platform rules

- [ ] No file under `backend/app` other than `backend/app/integrations/mca/**` imports an HTTP client for MCA or references an MCA portal URL.
- [ ] Known gaps 1–12 in [README.md](README.md) are either resolved or explicitly accepted as deferred by the sign-off below.

---

## 5. Required verification commands

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m pytest tests/test_mca_integration_models.py -q
cd backend && python -m pytest tests/test_access_ai_review_and_secrets.py -q -k mca_connection
cd frontend && npx tsc --noEmit
cd frontend && npm run build
```

Manual API checks use two tenants and two users (one `admin`, one `member`); see [TESTING.md](TESTING.md) section 6 for the request sequence.

---

## 6. Evidence to capture

- Output of `alembic heads` before and after upgrade; `\d mca_sync_jobs` from `psql` showing FKs and indexes.
- HTTP transcripts (status code + body) for each criterion in 4.2–4.4, with request IDs.
- Screenshots of `#mca-integration` and `#mca-integration/<id>` at desktop width and 390 px.
- pytest summary lines and the `tsc` / `build` exit codes.

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Backend reviewer | | | |
| Frontend reviewer | | | |
| Security reviewer | | | |
| Product owner | | | |
