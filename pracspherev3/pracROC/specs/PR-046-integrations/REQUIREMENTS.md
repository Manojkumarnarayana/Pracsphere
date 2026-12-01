# PR-046-integrations — REQUIREMENTS.md

## 1. Purpose

Testable requirements for the Integrations batch, each with its status in the working tree on 2026-10-03 and the evidence path. Module code `INT`.

---

## 2. Scope

Covers the connection register (`integration_connections`), run records (`integration_runs`), history (`integration_history`), the `/api/v1/integrations*` router, the `#integrations*` screens and their tests. Provider adapters are included as `Planned` requirements because the master plan names them as this batch's deliverable.

---

## 3. Backend (`REQ-INT-BE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-BE-001 | The backend must expose SQLAlchemy models `IntegrationConnection`, `IntegrationRun`, `IntegrationHistory` registered in `app.models`. | Built | `backend/app/models/integration_{connection,run,history}.py`; `backend/app/models/__init__.py` lines 271–273 |
| REQ-INT-BE-002 | `integration_code`, `integration_type` and connection `status` must be normalised to upper case on create and update. | Built | `create_integration`, `update_integration` in `backend/app/api/v1/integrations.py` |
| REQ-INT-BE-003 | Run `run_type`, `direction`, `status` and history `event_type`, `from_status`, `to_status` must be normalised to upper case on create. | Built | `create_run`, `create_history` |
| REQ-INT-BE-004 | A duplicate `(tenant_id, integration_code)` must be rejected with HTTP 409 and the session rolled back. | Built | `create_integration` catches `IntegrityError` |
| REQ-INT-BE-005 | `integration_type` and connection / run statuses must be restricted to the documented vocabularies. | Planned | no validation in schema or router |
| REQ-INT-BE-006 | Connection and run status transitions must follow a state machine; `status = DISABLED` must imply `enabled = false`. | Planned | — |
| REQ-INT-BE-007 | A common adapter interface must exist and at least one provider adapter must implement it. | Planned | `backend/app/integrations/**` are placeholders |
| REQ-INT-BE-008 | Runs must be executed by a worker that writes `started_at`, `completed_at`, counters and status; API callers must not set terminal states directly. | Planned | `backend/app/workers/*` are placeholders; `create_run` accepts any status |

---

## 4. Database (`REQ-INT-DB`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-DB-001 | Tables `integration_connections`, `integration_runs`, `integration_history` must be created by an Alembic migration in the linear chain. | Built | `backend/migrations/versions/0046_integrations.py` (`revises 0045_automation`; `0047_enterprise_rbac` revises it) |
| REQ-INT-DB-002 | Every table must carry a non-null, indexed `tenant_id` with `ON DELETE CASCADE` to `tenants.id`. | Built | migration `ForeignKeyConstraint` + `ix_*_tenant_id` indexes |
| REQ-INT-DB-003 | `integration_runs` and `integration_history` must reference `integration_connections.id` with `ON DELETE CASCADE` and an index. | Built | `ix_integration_runs_integration_id`, `ix_integration_history_integration_id` |
| REQ-INT-DB-004 | `(tenant_id, integration_code)` must be unique. | Built | `uq_integration_connection_tenant_code` |
| REQ-INT-DB-005 | Status and enabled columns must be indexed for dashboard filters. | Built | `ix_integration_connections_status`, `ix_integration_connections_enabled`, `ix_integration_runs_status` (migration only) |
| REQ-INT-DB-006 | Model definitions must declare the same indexes as the migration. | Partial | the three status / enabled indexes are absent from the models |
| REQ-INT-DB-007 | History rows must record the acting user. | Planned | no `actor_*` column |

---

## 5. API (`REQ-INT-API`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-API-001 | `GET /api/v1/integrations` must list the tenant's connections, filterable by `q`, `integration_type`, `provider_name`, `status`, `enabled`, ordered by `integration_name`. | Built | `list_integrations` |
| REQ-INT-API-002 | `POST /api/v1/integrations` must create a connection and return 201 with the created row. | Built | `create_integration` |
| REQ-INT-API-003 | `GET /api/v1/integrations/runs` must return the tenant's newest runs with optional `status` and `limit` (1–500, default 100). | Built | `list_tenant_runs`, declared before the `{integration_id}` route |
| REQ-INT-API-004 | `GET` / `PATCH /api/v1/integrations/{integration_id}` must return 404 for a connection outside the caller's tenant. | Built | `get_integration_or_404` |
| REQ-INT-API-005 | Run and history list / create routes must verify the parent connection belongs to the tenant before acting. | Built | each handler calls `get_integration_or_404` first |
| REQ-INT-API-006 | All list routes must support pagination. | Partial | only `GET /integrations/runs` has `limit`; no `offset` anywhere |
| REQ-INT-API-007 | Endpoints to test a connection, trigger a run and enable / disable with history must exist. | Planned | proposals in API.md section 7 |
| REQ-INT-API-008 | Error bodies must use the platform shape (`detail` + `error{code,message,request_id}`). | Built | inherited from `backend/app/core/exceptions.py` |

---

## 6. Frontend (`REQ-INT-FE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-FE-001 | `#integrations` must render a dashboard with summary cards and a connection table loaded from the API. | Built | `IntegrationsDashboardPage.tsx` (`listIntegrations`) |
| REQ-INT-FE-002 | `#integrations/<uuid>` must render connection details, runs and history from the API. | Built | `IntegrationDetailsPage.tsx`; `App.tsx` pattern route lines 443–444 |
| REQ-INT-FE-003 | The sidebar must contain an Integrations group linking the dashboard, MCA and Tally screens. | Built | `frontend/src/app/navigation.ts` lines 295–305 |
| REQ-INT-FE-004 | Dashboard must offer filters for Integration Type, Status and Last Sync, and actions Add Integration, Configure, Test Connection, Sync Now, View Logs. | Planned | only a free-text search exists |
| REQ-INT-FE-005 | Screens must show loading, empty and error states using shared `ui` primitives (`QueryState`, `Page`, `SectionCard`, `StatusTag`). | Planned | dashboard has none; details shows a plain "Loading integration..." text |
| REQ-INT-FE-006 | The API client must expose create / update / run / history write functions and the tenant-wide runs feed. | Planned | `frontend/src/api/integrations.ts` has only 4 read functions |
| REQ-INT-FE-007 | `#integrations/tally` must present the Tally connection (mapped company, sync direction, ledger mapping, unmapped accounts). | Planned | `TallyIntegrationPage.tsx` renders `PendingScreen` |
| REQ-INT-FE-008 | Navigation between screens must use the hash-router helper rather than direct `window.location.hash` writes. | Partial | dashboard writes `window.location.hash` directly |

---

## 7. Security (`REQ-INT-SEC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-SEC-001 | Every route must require a valid Bearer token and `X-Tenant-ID` resolved to an active membership. | Built | `Depends(get_tenant_context)` on all 9 handlers |
| REQ-INT-SEC-002 | Create / update / run / history writes must be restricted to `owner`, `admin` or superuser. | Built | `require_admin` |
| REQ-INT-SEC-003 | `credential_reference`, `oauth_connection_reference`, `webhook_reference` must never be returned verbatim; a set value is masked and an unset value is `null`. | Built | `IntegrationConnectionRead._mask_reference`; test `test_integration_responses_mask_connection_references` |
| REQ-INT-SEC-004 | A `PATCH` that echoes the mask must not overwrite the stored reference. | Built | `update_integration`; test `test_integration_update_ignores_the_mask_echoed_back` |
| REQ-INT-SEC-005 | Reference columns must accept only recognised reference schemes, and raw secrets must be rejected. | Planned | no validator |
| REQ-INT-SEC-006 | `config_json`, `scopes_json`, `notes`, `error_message` and run metadata must not expose secrets (masking, scanning or storage outside the row). | Planned | returned verbatim |
| REQ-INT-SEC-007 | Authorization must move to permission codes (for example `integrations.read`, `integrations.manage`) when PR-047 is adopted by this router. | Planned | router uses role set only; no such codes are seeded |

---

## 8. Audit (`REQ-INT-AUD`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-AUD-001 | Creating a connection must append `INTEGRATION_CREATED` with `to_status`. | Built | `create_integration` |
| REQ-INT-AUD-002 | Changing connection status must append `INTEGRATION_STATUS_CHANGED` with `from_status` / `to_status`. | Built | `update_integration` |
| REQ-INT-AUD-003 | Creating a run must append `INTEGRATION_RUN_CREATED` with `related_reference_type = "RUN"` and the run id. | Built | `create_run` |
| REQ-INT-AUD-004 | Toggling `enabled`, rotating any reference and editing `config_json` / `base_url` must append history. | Planned | no history for non-status fields |
| REQ-INT-AUD-005 | History rows must carry the actor and reach the central audit trail. | Planned | no actor column; `backend/app/audit/*` placeholders |

---

## 9. Tenancy (`REQ-INT-TEN`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-TEN-001 | Every `SELECT` must filter on `context.tenant.id`. | Built | all handlers; test `test_tenant_run_listing_is_scoped_and_limited` |
| REQ-INT-TEN-002 | Every `INSERT` must set `tenant_id` from the context, never from the body. | Built | schemas carry no `tenant_id` field |
| REQ-INT-TEN-003 | A tenant-isolation test against a live database must prove cross-tenant 404 on every id route. | Planned | none exists |

---

## 10. Testing (`REQ-INT-TEST`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-TEST-001 | Model construction tests for all three tables. | Built | `backend/tests/test_integration_models.py` |
| REQ-INT-TEST-002 | Masking, mask-echo and scoped-listing tests. | Built | `backend/tests/test_access_ai_review_and_secrets.py` |
| REQ-INT-TEST-003 | API tests for all 9 routes including 403 for a `member` role and 409 for duplicate codes. | Planned | — |
| REQ-INT-TEST-004 | Frontend unit tests for the dashboard and details screens. | Planned | — |

---

## 11. Documentation (`REQ-INT-DOC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-INT-DOC-001 | This folder must contain the 12 standard documents consistent with the working tree. | Built | `specs/PR-046-integrations/*.md` (this review) |
| REQ-INT-DOC-002 | `docs/architecture/integration-layer.md` and `docs/api/webhooks.md` must describe the adapter interface and webhook conventions. | Built | both documents now carry "Current implementation" and "Target design" sections (the adapter interface and webhook delivery they describe are themselves `Planned`) |

---

## 12. Traceability summary

| Group | Built | Partial | Planned |
| --- | --- | --- | --- |
| BE | 4 | 0 | 4 |
| DB | 5 | 1 | 1 |
| API | 6 | 1 | 1 |
| FE | 3 | 1 | 4 |
| SEC | 4 | 0 | 3 |
| AUD | 3 | 0 | 2 |
| TEN | 2 | 0 | 1 |
| TEST | 2 | 0 | 2 |
| DOC | 2 | 0 | 0 |

Statuses are from a static read of the source; nothing was executed.
