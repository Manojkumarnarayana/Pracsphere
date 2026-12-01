# PR-046-integrations — ACCEPTANCE.md

## 1. Purpose

Observable criteria a reviewer must confirm before PR-046 is accepted, the commands that produce the evidence, and the sign-off record. Acceptance is a human decision; this document only prepares it.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Static review on 2026-10-03 found the connection register, API, migration and read-only screens present and the adapter layer, vocabularies, state machines, secret handling, audit actor, UI actions and most tests absent. No command was executed.

---

## 3. Dependencies

- Migrations `0002_authentication` … `0045_automation` applied; upgrading to `0046_integrations` must then complete without error (not executed in this review), and `0047_enterprise_rbac` chains from it (`down_revision = "0046_integrations"`, confirmed statically).
- A tenant with one `owner` or `admin` membership and one `member` membership for authorization checks.
- Frontend built against a backend exposing `/api/v1/integrations`.

---

## 4. Acceptance criteria

### 4.1 Data and migration

- [ ] `alembic upgrade head` creates `integration_connections`, `integration_runs`, `integration_history` with the indexes and unique constraint listed in DATABASE.md.
- [ ] `alembic downgrade -1` from `0046_integrations` drops the three tables in dependency order and leaves `0045_automation` current.
- [ ] Inserting two connections with the same `integration_code` in one tenant fails on `uq_integration_connection_tenant_code`; the same code in two tenants succeeds.
- [ ] Deleting a connection cascades to its runs and history.

### 4.2 API behaviour

- [ ] `POST /api/v1/integrations` as `admin` returns 201; the body shows `credential_reference: "********"` when a reference was supplied and `null` when it was not.
- [ ] The same `POST` as `member` returns 403 with `detail = "Integration administration permission required"`.
- [ ] A second `POST` with the same `integration_code` returns 409 `"Integration code already exists"`.
- [ ] `GET /api/v1/integrations?status=connected&enabled=true` returns only matching rows (filter upper-cases the status).
- [ ] `PATCH` with `{"credential_reference": "********", "integration_name": "Renamed"}` renames the connection and leaves the stored reference unchanged; `PATCH` with a new reference replaces it.
- [ ] `PATCH` changing `status` appends an `INTEGRATION_STATUS_CHANGED` history row with correct `from_status` / `to_status`; a `PATCH` that does not change status appends nothing.
- [ ] `POST .../runs` returns 201 and appends `INTEGRATION_RUN_CREATED` with `related_reference_id` equal to the run id.
- [ ] `GET /api/v1/integrations/runs?status=failed&limit=5` returns at most 5 rows, newest first, all from the caller's tenant; `limit=0` and `limit=501` return 422.
- [ ] Every `{integration_id}` route returns 404 for an id that belongs to another tenant, and 400 / 403 / 404 from `get_tenant_context` when the header is missing, the caller is not a member or the tenant is inactive.
- [ ] Error bodies carry `detail` and `error.code` / `error.message` / `error.request_id`.

### 4.3 Frontend

- [ ] `#integrations` shows Connections / Connected / Degraded / Errors counts that match the API list, and the table links each row to `#integrations/<id>`.
- [ ] `#integrations/<id>` shows connection details with references rendered as `********` or `-`, a Sync Runs table and an Activity History table.
- [ ] `#integrations/tally` renders the `PendingScreen` placeholder titled "Tally Integration" (accepted as a known placeholder, not as a feature).
- [ ] `npx tsc --noEmit` and `npm run build` complete without errors.

### 4.4 Target items (must be delivered or explicitly deferred in the sign-off)

- [ ] Vocabularies and state machines enforced (REQ-INT-BE-005, -006).
- [ ] Reference scheme validation and secret-store resolution (REQ-INT-SEC-005, -006).
- [ ] Actor on history rows and history for `enabled` / reference / config changes (REQ-INT-AUD-004, -005).
- [ ] Adapter interface with one provider adapter run by a worker (REQ-INT-BE-007, -008).
- [ ] Pagination on all list routes (REQ-INT-API-006).
- [ ] Dashboard filters and actions, loading / empty / error states, Tally screen wired (REQ-INT-FE-004 … -007).

---

## 5. Required verification commands

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m pytest tests/test_integration_models.py -q
cd backend && python -m pytest tests/test_access_ai_review_and_secrets.py -q -k integration
cd backend && python -m pytest tests/test_integration_hardening.py -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
```

Manual API probe (replace token, tenant and id):

```bash
curl -s -H "Authorization: Bearer $TOKEN" -H "X-Tenant-ID: $TENANT" \
  http://127.0.0.1:8010/api/v1/integrations
curl -s -X POST -H "Authorization: Bearer $TOKEN" -H "X-Tenant-ID: $TENANT" \
  -H "Content-Type: application/json" \
  -d '{"integration_code":"tally_prime","integration_name":"Tally Prime","integration_type":"accounting","provider_name":"Tally","credential_reference":"vault://tally/prod"}' \
  http://127.0.0.1:8010/api/v1/integrations
```

---

## 6. Evidence to capture

- Alembic output for upgrade and downgrade, with `\d integration_connections` showing indexes and the unique constraint.
- HTTP transcripts for the 201 / 403 / 409 / 404 / 422 cases above, showing masked references.
- Screenshots of `#integrations`, `#integrations/<id>` and `#integrations/tally` against the mock screens in `specs/mockscreens/22-integrations/`.
- pytest summary lines and `tsc` / `build` exit codes.

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Product owner | | | |
| Backend reviewer | | | |
| Frontend reviewer | | | |
| Security reviewer | | | |
| QA | | | |
