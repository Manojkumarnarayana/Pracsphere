# PR-033-mca-integration — README.md

## Overview

**PR-033 — MCA Integration Layer** gives PracROC an internal, provider-neutral record of its relationship with the Ministry of Corporate Affairs (MCA) data sources: which connection profiles a tenant has, which synchronisation jobs were requested for which entity, what each job captured (snapshots) and how its status moved over time (history).

The master plan describes the batch as "create abstract integration services" with the interface `get_company_master, get_director_master, get_din_status, get_kyc_status, get_charge_data, get_srn_status, get_filing_status, get_public_documents`, and insists that compliance logic is never tightly coupled to portal automation.

As built on 2026-10-03 the batch delivers the **data foundation only**: four tenant-scoped tables, a CRUD router under `/api/v1/mca/*`, a read-only dashboard and a sync-job details screen. No adapter interface exists in code, no live MCA call is made and no snapshot is ever applied to the entity master. The earlier stub for this folder stated the same limitation ("This batch does not claim unsupported direct MCA automation") and that statement remains true.

Each document in this folder states the target (what the batch must deliver) and records what exists in the working tree as of the static review on 2026-10-03. Nothing was executed.

---

## Specification ID

```text
PR-033
```

Requirement code used in this folder: `MCI` (for example `REQ-MCI-BE-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| MCA connection profiles (tenant-scoped, credential references masked in responses) | Built | `backend/app/models/mca_connection.py`, `backend/app/schemas/mca_integration.py` |
| Sync jobs linked to tenant, optional connection and optional entity | Built | `backend/app/models/mca_sync_job.py`, `backend/app/api/v1/mca_integration.py` |
| Snapshots (raw payload + parsed summary as text) per sync job | Built | `backend/app/models/mca_snapshot.py` |
| Sync history (status transitions, manual events) | Built | `backend/app/models/mca_sync_history.py`; written automatically by `create_sync_job` and `update_sync_job` |
| Migration `0033_mca_integration` | Built | `backend/migrations/versions/0033_mca_integration.py` |
| REST API (11 routes) | Built | `backend/app/api/v1/mca_integration.py`, registered in `backend/app/api/router.py` |
| Controlled vocabularies for `sync_type`, `source`, `status`, `parsed_status` | Planned | Values are free text `String(40/80)`; the router only upper-cases them |
| Sync-job state machine (allowed transitions) | Planned | `update_sync_job` accepts any `status` string |
| Abstract adapter interface (`get_company_master` … `get_public_documents`) | Planned | `backend/app/integrations/mca/{client,company_master,directors,public_documents,srn}.py` are 2-line comment placeholders; `integrations/mca/adapters/` holds only `__init__.py` and `.gitkeep` |
| Background execution of sync jobs | Planned | `backend/app/workers/*` are placeholders; status is set by the API caller |
| Applying a snapshot to the entity master under human review | Planned | No code reads `mca_snapshots` except the list endpoint |
| MCA Integration dashboard | Partial | `frontend/src/pages/mca-integration/McaIntegrationDashboardPage.tsx` — wired, read-only, no actions |
| MCA sync details | Partial | `frontend/src/pages/mca-integration/McaSyncDetailsPage.tsx` — wired, read-only |
| MCA Intelligence dashboard and Company Master Lookup | Built | `frontend/src/pages/mca-intelligence/McaIntelligenceDashboardPage.tsx`, `CompanyMasterLookupPage.tsx` — read synced data through `frontend/src/api/mcaIntelligence.ts`; no live lookup |
| Frontend API client (read functions only) | Partial | `frontend/src/api/mcaIntegration.ts` — no create/update calls |
| Backend tests | Partial | `backend/tests/test_mca_integration_models.py` (4 model tests); masking tests in `backend/tests/test_access_ai_review_and_secrets.py` |
| Frontend tests | Partial | Route and sidebar resolution only |

---

## Scope

- Tenant-scoped MCA connection profiles: provider, environment, connection type, account label, opaque references to externally held credentials/configuration, active flag, notes.
- Sync jobs: type, source, status, requested/started/completed timestamps, external reference, error code and message, optional link to a connection and an entity.
- Snapshots: typed captures attached to a job with `summary_json`, `raw_payload_json`, `parsed_status`, `effective_at`, `document_reference`.
- Sync history: event type, from/to status, event time, external reference, notes; written automatically on job creation and status change, and appendable by administrators.
- Source types `MANUAL`, `IMPORT`, `API`, `PORTAL_SYNC` and sync types `MASTER_DATA`, `SIGNATORIES`, `CHARGES`, `DIN`, `PUBLIC_DOCUMENTS`, `FILING_STATUS`, `OTHER` (target vocabularies; not enforced in code, see Known Gaps).
- Dashboard and details screens under `#mca-integration`.
- Target: a provider-neutral adapter interface in `backend/app/integrations/mca/` behind which any future MCA V3 API, licensed data vendor or manual import is implemented.

## Out of Scope

- Any live call to the MCA portal or to MCA V3 APIs; scraping of portal HTML (forbidden by platform rule 8).
- Storage of MCA login credentials, passwords, API keys or OTP material (the table holds references only).
- Public document records and classification (PR-034), SRN / challan tracking (PR-022), DSC (PR-023), company and LLP master sync state tables `company_mca_sync_states` / `llp_mca_sync_states` (PR-007 / PR-008).
- Generic third-party integrations such as Tally, email or webhooks (PR-046, table `integration_connections`).
- Automatic reconciliation of snapshots against the entity master; the read-only comparison endpoint `GET /api/v1/mca-intelligence/sync-states` in `backend/app/api/v1/mca_intelligence.py` reads `company_mca_sync_states.raw_snapshot_json`, not this batch's `mca_snapshots`.

---

## Dependencies

Upstream (this batch builds on):

- [PR-001-foundation](../PR-001-foundation/README.md) — app bootstrap, error body, `TimestampMixin`.
- [PR-002-authentication](../PR-002-authentication/README.md) — Bearer JWT, `get_current_user`.
- [PR-003-tenancy](../PR-003-tenancy/README.md) — `X-Tenant-ID`, `TenantContext`, `tenants` table (FK target).
- [PR-006-entity-master](../PR-006-entity-master/README.md) — `entities` table (FK target of `mca_sync_jobs.entity_id`).
- [PR-032-fixed-assets](../PR-032-fixed-assets/README.md) — previous Alembic revision `0032_fixed_assets`.

Downstream (rely on this batch):

- [PR-034-public-documents](../PR-034-public-documents/README.md) — `public_documents.mca_sync_job_id` references `mca_sync_jobs.id` (`ondelete="SET NULL"`); `backend/app/api/v1/public_documents.py` validates that the job belongs to the tenant.
- [PR-046-integrations](../PR-046-integrations/README.md) — the Integrations sidebar group links to `#mca-integration`.
- [PR-022-srn-challan-ack](../PR-022-srn-challan-ack/README.md), [PR-007-company-master](../PR-007-company-master/README.md), [PR-009-directors-kmp](../PR-009-directors-kmp/README.md) — intended consumers of `get_srn_status`, `get_company_master`, `get_director_master` / `get_din_status` once adapters exist.

---

## As-Built Implementation Map

| Concern | Path |
| --- | --- |
| Generator script | `scripts/P033.ps1` (working tree is authoritative; the schema masking and `active` handling were added after generation) |
| Models | `backend/app/models/mca_connection.py`, `mca_sync_job.py`, `mca_snapshot.py`, `mca_sync_history.py`; exported from `backend/app/models/__init__.py` |
| Migration | `backend/migrations/versions/0033_mca_integration.py` (`revision = "0033_mca_integration"`, `down_revision = "0032_fixed_assets"`) |
| Schemas | `backend/app/schemas/mca_integration.py` (`MASKED_REFERENCE`, `mask_reference`, `McaConnection{Create,Update,Read}`, `McaSyncJob{Create,Update,Read}`, `McaSnapshot{Create,Read}`, `McaSyncHistory{Create,Read}`) |
| Router | `backend/app/api/v1/mca_integration.py` (`router`, tag `mca-integration`), included in `backend/app/api/router.py` with `settings.api_prefix` (`/api/v1`) |
| Adapter placeholders | `backend/app/integrations/mca/client.py`, `company_master.py`, `directors.py`, `public_documents.py`, `srn.py`, `adapters/__init__.py` (no logic) |
| Frontend pages | `frontend/src/pages/mca-integration/McaIntegrationDashboardPage.tsx`, `McaSyncDetailsPage.tsx`; `frontend/src/pages/mca-intelligence/McaIntelligenceDashboardPage.tsx`, `CompanyMasterLookupPage.tsx`, `PublicDocumentsReportPage.tsx` |
| Frontend API client | `frontend/src/api/mcaIntegration.ts` |
| Routes | `frontend/src/App.tsx`: `#mca-integration`, `#mca-integration/<uuid>`, `#mca-intelligence`, `#mca-intelligence/company-lookup` |
| Sidebar | `frontend/src/app/navigation.ts`: group `integrations` → "MCA Integration"; group `mca-intelligence` → "MCA Intelligence Dashboard", "Company Master Lookup" |
| Backend tests | `backend/tests/test_mca_integration_models.py`; `test_mca_connection_responses_mask_credentials` and `test_mca_connection_update_ignores_the_mask_and_null_active` in `backend/tests/test_access_ai_review_and_secrets.py` |
| Frontend tests | none |

---

## Known Gaps

### Built 2026-10-31: MCA lookups through pracBrowser

- Adapter boundary: `backend/app/integrations/mca/client.py` (provider-neutral `McaLookupProvider`, `LookupRequest`, `ProviderStatus`), `pracbrowser.py` (`POST {PRACBROWSER_URL}/api/jobs`, service key scope `jobs`, `X-Prac-Tenant` = the PracAuth firm, `Idempotency-Key` = the `mca_sync_jobs.id`, `data_class: public`, `purpose: roc_filing`; never raises; "not configured" when `PRACBROWSER_URL` / `PRACBROWSER_SERVICE_KEY` / `PRACBROWSER_SESSION_ID` or the PracAuth firm is unset), `company_master.py` (portal field names -> master field keys), `srn.py`.
- Service `backend/app/services/mca_lookup.py`; migration `0081_mca_lookup_jobs` adds `job_type`, `lookup_value`, `filing_id`, `requested_by_user_id` to `mca_sync_jobs`. Each request is an `mca_sync_jobs` row (`source = PORTAL_SYNC`) with history rows (`SYNC_JOB_CREATED`, `PROVIDER_ACCEPTED` / `PROVIDER_REFUSED`, `SYNC_STATUS_CHANGED`). A refused or unreachable pracBrowser gives a `FAILED` row with the reason; an open lookup (< 2 h) blocks a second request for the same record (409 `lookup_in_progress`).
- Routes: `GET /mca/lookups/status`, `GET /mca/lookups?entity_id=&filing_id=&job_type=&limit=`, `POST /mca/lookups/company-master/{entity_id}`, `POST /mca/lookups/srn-status/{filing_id}`. Writes need owner/admin or `mca_integration.write`, or the record's own module (`company_master.write` / `llp_master.write` / `filings.write`). Only the tenant mapped to the PracAuth firm can request lookups (409 `tenant_not_mapped`), because pracBrowser reports results only to that firm.
- Webhook `POST /api/events/pracsi` (pracbrowser): every `job.*` event moves the matching lookup (closed lookups never move again); a completed `mca.company_master` for `entity:<uuid>` is stored as an `mca_snapshots` row (`COMPANY_MASTER`, `PENDING_REVIEW`) and as the entity's company / LLP MCA sync-state snapshot (outcome `snapshot_recorded`), which the existing company-master comparison reads. The master is never overwritten: a person accepts each value in Compare MCA Data. A completed `mca.srn_status` is stored as an `SRN_STATUS` snapshot; the filing reference is updated by the existing SRN handling. Results for jobs started in pracBrowser itself with an `entity:` ref of this tenant are kept the same way.
- Frontend: `McaLookupAction` (`frontend/src/pages/mca-integration/components/`) — "Fetch from MCA" in the Company Master header, "Check SRN status" on Filing Details (when the filing has an SRN); latest job status, polled every 10 s while open, disabled with the reason when not configured.
- Tests: `backend/tests/test_mca_lookup.py` (fake pracBrowser over httpx MockTransport), `frontend/src/pages/mca-integration/components/mcaLookup.test.ts`.

Still not built: no MCA playbook (`mca.company_master`, `mca.srn_status`) is published in pracAgentChromeEX / pracBrowser yet (only `mock.*` seeds), so a real lookup is refused with `unknown_job_type` until one is; no status poll of pracBrowser (`GET /api/jobs/{id}`) when the webhook cannot reach PracROC (nginx does not proxy `/api/events/*`, see `docs/integration/pracsi-integration.md`); no director / DIN / charge / public-document lookups; the LLP master has no field-by-field review screen (its snapshot shows only in MCA Intelligence); downloaded portal files are referenced (`pracbrowser:file:<id>`) but not copied into PracROC documents.

### Earlier gaps (2026-10-03 review; items 1, 4, 5, 9 and 10 are now partly addressed above)


1. The abstract adapter interface required by the master plan does not exist. `backend/app/integrations/mca/*` are comment-only placeholders and none of the eight functions (`get_company_master` … `get_public_documents`) is declared anywhere in `backend/app`.
2. `sync_type`, `source`, `status`, `parsed_status`, `event_type`, `environment` and `connection_type` are free-text columns. The vocabularies listed in SPEC.md are not validated by the Pydantic schemas or the router; only `.upper()` is applied.
3. There is no state machine. `PATCH /mca/sync-jobs/{job_id}` accepts any `status`, and `POST /mca/sync-jobs` accepts a client-supplied initial `status` (default `PENDING`), so a job can be created directly as `COMPLETED`.
4. Sync jobs are never executed. No worker, scheduler or adapter picks up a `PENDING` job; `started_at`, `completed_at`, `error_code` and `error_message` are set by the API caller.
5. Snapshots are terminal. Nothing compares `mca_snapshots.summary_json` with the entity master or queues a human review before any MCA-derived value becomes statutory data (platform rule 5).
6. History rows carry no actor. `mca_sync_history` has no `actor_user_id` column and the router does not record `context.user`, so the audit trail says what changed but not who changed it.
7. No `DELETE` routes, no pagination and no `limit` on list endpoints; all rows of the tenant are returned.
8. `McaSnapshotRead` omits `created_at` / `updated_at` and `McaSyncJobRead` omits `updated_at`, so the UI cannot show when a snapshot was captured except via `effective_at`.
9. The dashboard and details pages are read-only: no form creates a connection or a sync job, and none of the mock-screen actions (Test Connection, Sync Company Data, Check SRN, Refresh KYC, View Logs) exists. The pages fetch with bare `useEffect` + `useState`, have no error state, show raw UUIDs for entity and connection and unformatted ISO timestamps, and bypass the `Page` / `StatCard` primitives and `DESIGN.md` page anatomy.
10. The MCA Intelligence screens read only what PracROC has stored (sync states, snapshots compared with the entity master, filings, directors, CHG-7 register). Company lookup searches PracROC's own companies; there is no live MCA lookup, refresh or import.
11. No API-level tests exist for tenant isolation of sync jobs, snapshots and history, for the `require_admin` guard on the six mutation routes, or for the automatic history rows.
12. Authorization is a local `require_admin` role check; no permission code for MCA integration exists in `backend/scripts/seed_permissions.py` or `backend/app/core/rbac.py` (PR-047).

---

## Mock Screens

| Screen | Image | Prompt | Built as |
| --- | --- | --- | --- |
| MCA Integration | `specs/mockscreens/22-integrations/22.2 mca-integration.png` | `specs/mockscreens/prompts/22-integrations/mca-integration.md` | `McaIntegrationDashboardPage.tsx` — wired, read-only; connection status, capability list, next sync and action buttons from the prompt are missing |
| MCA Intelligence Dashboard | `specs/mockscreens/15-mca-intelligence/15.2 mca-intelligence-dashboard.png` | `specs/mockscreens/prompts/15-mca-intelligence/mca-intelligence-dashboard.md` | `McaIntelligenceDashboardPage.tsx` — built from synced data |
| Company Master Lookup | `specs/mockscreens/15-mca-intelligence/15.1 company-master-lookup.png` | `specs/mockscreens/prompts/15-mca-intelligence/company-master-lookup.md` | `CompanyMasterLookupPage.tsx` — built over PracROC data |
| Integrations Dashboard | `specs/mockscreens/22-integrations/22.1 integrations-dashboard.png` | `specs/mockscreens/prompts/22-integrations/integrations-dashboard.md` | belongs to [PR-046-integrations](../PR-046-integrations/README.md); links to `#mca-integration` |

The sync-job details screen has no dedicated mock; it is derived from the "View Logs" and "last sync / errors" areas of 22.2.

---

## Document Index

| File | Content |
| --- | --- |
| [README.md](README.md) | This overview, status, implementation map and known gaps |
| [SPEC.md](SPEC.md) | Specification, domain model, architecture, platform-rule compliance, definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-MCI-*` requirements with status and evidence |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands and sign-off table (NOT ACCEPTED) |
| [API.md](API.md) | The 11 routes of `backend/app/api/v1/mca_integration.py` with schemas, status codes and examples |
| [DATABASE.md](DATABASE.md) | The four tables, keys, indexes, status values and integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, sidebar entries, screens, API client, state handling and gaps |
| [BACKEND.md](BACKEND.md) | Module layout, every handler and helper, rules enforced, planned service layer |
| [SECURITY.md](SECURITY.md) | Authentication, tenant isolation, authorization matrix, credential handling, gaps |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps, required tests, commands |
| [MIGRATION.md](MIGRATION.md) | Revision `0033_mca_integration`: tables, indexes, downgrade, rollback notes |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist with statically verified items ticked |

---

## Related Documentation

- Root [DESIGN.md](../../DESIGN.md) — page anatomy (section 5), components (6), screen inventory (8: folders `15-mca-intelligence`, `22-integrations`).
- Root [SECURITY.md](../../SECURITY.md) — configuration rules and HTTP behaviour that apply to every router.
- Root [CLAUDE.md](../../CLAUDE.md) and [AGENTS.md](../../AGENTS.md) — platform rules (adapters only, audit sensitive changes, human review of AI/imported statutory data).
- [docs/mca/integration-boundaries.md](../../docs/mca/integration-boundaries.md), [docs/mca/mca-v3.md](../../docs/mca/mca-v3.md), [docs/mca/company-master.md](../../docs/mca/company-master.md), [docs/mca/director-master.md](../../docs/mca/director-master.md), [docs/mca/srn.md](../../docs/mca/srn.md), [docs/mca/public-documents.md](../../docs/mca/public-documents.md).
- [docs/architecture/integration-layer.md](../../docs/architecture/integration-layer.md), [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md).
- [docs/api/conventions.md](../../docs/api/conventions.md), [docs/api/errors.md](../../docs/api/errors.md).
- [docs/database/migrations.md](../../docs/database/migrations.md), [docs/database/tenancy.md](../../docs/database/tenancy.md).
- [Specification index](../README.md).
