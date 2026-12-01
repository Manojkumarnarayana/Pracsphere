# PR-035-regulatory-updates — ACCEPTANCE.md

## 1. Purpose

This document defines the acceptance criteria for **PR-035 — Regulatory Updates** of **PracROC**. Acceptance is a human decision recorded in the sign-off table after the verification commands in section 5 have been run and the evidence in section 6 captured. The static review of 2026-10-03 executed nothing; every box below is left open.

The original stub listed ten one-line criteria (update can be created; authority/type/title/summary, dates, references stored; impacts linked; action-required and due date tracked; acknowledgement and implementation status tracked; history stored; dashboard/details UI exists; migration and checks pass). They are preserved and expanded here.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

| Pre-condition | State on 2026-10-03 |
|---|---|
| Backend tables, schemas and router exist | Yes (static) |
| Frontend dashboard and details wired | Yes (static) |
| Impact Analysis screen wired | Yes (static) |
| Frontend create/edit path | No |
| Pagination, permission codes, enforced vocabularies | No |
| Tests beyond model/query-shape tests | No |

---

## 3. Dependencies

- PR-001, PR-002, PR-003 accepted (error envelope, Bearer auth, `X-Tenant-ID` context).
- PR-006 accepted (`entities` table for impact links).
- Migration chain through `0034_public_documents` applied; `0052_documents_slice` applied for the impact detail columns (it is one of nine `0052_*` branches joined by the merge revision `0053_mockscreen_merge`; see `MIGRATION.md` section 5).

---

## 4. Acceptance criteria

### 4.1 Database and migration

- [ ] `alembic upgrade` to a revision including `0035_regulatory_updates` creates `regulatory_updates`, `regulatory_update_impacts`, `regulatory_update_history` with the indexes named in `DATABASE.md`.
- [ ] Applying `0052_documents_slice` adds `impact_level`, `affected_forms`, `due_date_impact`, `system_change_required`, `deadline`.
- [ ] `alembic downgrade -1` from each of those revisions removes exactly what it added.
- [ ] Deleting a tenant cascades to all three tables; deleting an entity nulls `entity_id` on impacts; deleting an update cascades to impacts and history.

### 4.2 Regulatory update record

- [ ] An owner/admin can `POST /api/v1/regulatory-updates` with `authority`, `update_type`, `title` and receive 201 with the generated `id`, defaults `status=ACTIVE`, `acknowledgement_status=UNACKNOWLEDGED`, `implementation_status=NOT_STARTED`, `action_required=false`.
- [ ] `authority`, `update_type`, `affected_module`, `impact_level` and the three statuses are stored upper-cased regardless of input case.
- [ ] Summary, publication and effective dates, `source_reference`, `source_url_reference`, `document_reference`, `applicability_scope`, `action_required`, `action_due_date` and `notes` round-trip through create and `GET`.
- [ ] `PATCH` changes only the supplied fields; `authority`, `update_type` and `title` sent in the body are ignored (they are not fields of `RegulatoryUpdateUpdate`, and Pydantic's default is `extra="ignore"`), as documented in `API.md`.
- [ ] A `GET` for an update belonging to another tenant returns 404 with `error.code = "not_found"`.
- [ ] A member (role `member`) receives 403 on `POST` and `PATCH`.

### 4.3 Impacts

- [ ] `POST /api/v1/regulatory-updates/{update_id}/impacts` with a valid tenant `entity_id` returns 201; with an `entity_id` from another tenant returns 400 `Invalid entity`.
- [ ] `affected_forms`, `due_date_impact`, `system_change_required`, `deadline`, `owner_reference` and `implementation_status` round-trip.
- [ ] `GET /api/v1/regulatory-update-impacts` returns only the caller's tenant rows and honours every filter listed in `API.md` section 4.7; results order by `deadline` ascending with nulls last.
- [ ] `PATCH /api/v1/regulatory-update-impacts/{impact_id}` for a foreign impact returns 404.

### 4.4 History

- [ ] Creating an update produces one history row with `event_type=REGULATORY_UPDATE_CREATED`, `to_status=ACTIVE`, `related_reference_type=SOURCE`.
- [ ] Patching `status` from `ACTIVE` to `ARCHIVED` produces one `STATUS_CHANGED` row with `from_status=ACTIVE`, `to_status=ARCHIVED`; patching other fields produces none (documented gap; acceptance may require the Planned behaviour instead).
- [ ] `POST …/history` stores a manual event with upper-cased `event_type`; `GET …/history` lists newest first.

### 4.5 Frontend

- [ ] `#regulatory-updates` loads the tenant's updates, shows the four counters, searches by title/summary/source via `q`, and opens `#regulatory-updates/<id>` from a row.
- [ ] `#regulatory-updates/<id>` shows the update fields, impacts table and history table; a bad id shows an error state (Planned — today the page stays on "Loading regulatory update...").
- [ ] `#regulatory-updates/impact-analysis?update=<id>` renders the impact register per mock `16.3`; impacts can be added, their status changed and tasks created from open actions.
- [ ] The sidebar shows Regulatory Updates → Regulatory Dashboard, Impact Analysis, MCA Schemes and highlights the active entry.
- [ ] Both wired pages render without horizontal scroll at 1280 px and show loading, empty and error states (Planned for error states).
- [ ] The separator between authority and type on the dashboard renders as `·`, not `·`.

### 4.6 Platform rules

- [ ] No statutory due date is hard-coded in this module (only user-entered `effective_date`, `action_due_date`, `deadline`).
- [ ] No MCA portal HTML is parsed; updates are entered manually or will arrive through PR-033 adapters.
- [ ] History rows cannot be modified or deleted through the API.

---

## 5. Required verification commands

Run from the repository root. None were executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade 0035_regulatory_updates
cd backend && python -m alembic upgrade 0052_documents_slice
cd backend && python -m pytest tests/test_regulatory_update_models.py -q
cd backend && python -m pytest tests/test_documents_slice_listings.py -q -k impact_register
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

Manual API probe (replace token, tenant and ids; `http://127.0.0.1:8010` is the default `VITE_API_BASE_URL` in `frontend/src/api/client.ts`, while `scripts/runbackend.py` starts uvicorn without `--port`, i.e. on uvicorn's default 8000, so use the port the backend actually listens on):

```bash
curl -s -X POST http://127.0.0.1:8010/api/v1/regulatory-updates \
  -H "Authorization: Bearer $TOKEN" -H "X-Tenant-ID: $TENANT" \
  -H "Content-Type: application/json" \
  -d '{"authority":"mca","update_type":"circular","title":"Extension of AOC-4 due date","action_required":true}'
```

---

## 6. Evidence to capture

- `alembic heads` and `alembic current` output before and after upgrade.
- `\d regulatory_updates`, `\d regulatory_update_impacts`, `\d regulatory_update_history` from `psql`.
- pytest output for the two test files.
- HTTP transcripts for: 201 create, 403 as member, 404 foreign tenant, 400 foreign entity, history list after status change.
- Screenshots of `#regulatory-updates`, `#regulatory-updates/<id>`, `#regulatory-updates/impact-analysis` at 1440 px and 1280 px.
- `tsc`, `build` and `test` output from the frontend.

---

## 7. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Product owner | | | |
| Backend reviewer | | | |
| Frontend reviewer | | | |
| Security reviewer | | | |
| QA | | | |
