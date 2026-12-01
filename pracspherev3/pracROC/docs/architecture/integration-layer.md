# Integration layer

This document describes how PracROC records its connections to MCA and to third-party services (batches PR-033 and PR-046), the adapter principle that every external call must follow, the MCA adapter interface from the master plan, and the target adapters (MCA, email, SMS, storage, accounting, webhooks) that are specified but not built. It is for engineers who will implement the first real adapter and for reviewers checking platform rule 8: use integration adapters; never couple the application to MCA portal HTML or screens.

## The adapter principle

```text
 compliance / filing / master-data modules
        │  call a Python interface, never a URL
        ▼
 backend/app/integrations/<provider>/   ← adapter: auth, retries, mapping to
        │                                  PracROC schemas, provenance
        ▼
 external system (MCA V3 APIs or data services, SMTP, SMS gateway,
                  S3, accounting software, outbound webhooks)
```

Rules that follow from the master plan and `CLAUDE.md` / `AGENTS.md`:

1. Business modules depend on an interface (`get_company_master()`, `send_email()`), not on a provider.
2. An adapter maps provider payloads into PracROC records and stores provenance (`source`, `external_reference`, raw payload) so a value can be traced back.
3. Data fetched from MCA never overwrites the entity master directly; it lands in a snapshot and is accepted field by field by a human (built today in PR-007, see below).
4. Scraping MCA portal HTML is out of scope; adapters target published APIs or files.
5. Secrets are referenced (`credential_reference`), never stored in integration rows. As built, the read schemas mask these references: `mask_reference` in `backend/app/schemas/integrations.py` and `backend/app/schemas/mca_integration.py` returns `"********"` for `credential_reference`, `oauth_connection_reference`, `webhook_reference`, `external_account_reference` and `configuration_reference`, and the `PATCH` handlers ignore the mask if a form echoes it back.

## Current implementation

### Files

| Piece | Path |
| --- | --- |
| MCA integration router (`/mca/connections`, `/mca/sync-jobs`) | `backend/app/api/v1/mca_integration.py` |
| Integrations router (`/integrations`) | `backend/app/api/v1/integrations.py` |
| MCA intelligence (read-only comparison view) | `backend/app/api/v1/mca_intelligence.py` |
| Entity-level MCA sync state and human review | `backend/app/api/v1/company_master.py` (`/entities/{id}/mca-sync-state`, `/company-master-comparison`, `/company-master-review`), `backend/app/api/v1/llp_master.py` (`/entities/{id}/llp-mca-sync-state`), `backend/app/services/company_master_service.py` |
| Models | `backend/app/models/mca_connection.py`, `mca_sync_job.py`, `mca_snapshot.py`, `mca_sync_history.py`, `company_mca_sync_state.py`, `llp_mca_sync_state.py`, `integration_connection.py`, `integration_run.py`, `integration_history.py` |
| Schemas | `backend/app/schemas/mca_integration.py`, `backend/app/schemas/integrations.py` |
| Migrations | `0033_mca_integration.py` (`down_revision = "0032_fixed_assets"`), `0046_integrations.py` (`down_revision = "0045_automation"`) |
| Tests | `backend/tests/test_mca_integration_models.py`, `test_integration_models.py`, `test_integration_hardening.py` |
| Frontend | `frontend/src/api/mcaIntegration.ts` (`listMcaConnections`, `listMcaSyncJobs`, `getMcaSyncJob`, `listMcaSnapshots`, `listMcaSyncHistory`), `frontend/src/api/integrations.ts` (`listIntegrations`, `getIntegration`, `listIntegrationRuns`, `listIntegrationHistory`); pages `frontend/src/pages/mca-integration/` (`#mca-integration`, `#mca-integration/<uuid>`, wired), `frontend/src/pages/integrations/` (`#integrations`, `#integrations/<uuid>` wired; `TallyIntegrationPage.tsx` at `#integrations/tally` is `PendingScreen`), `frontend/src/pages/mca-intelligence/` (both pages `PendingScreen`) |
| Adapter packages | `backend/app/integrations/mca/{client,company_master,directors,srn,public_documents}.py`, `integrations/mca/adapters/`, `integrations/{email,sms,storage,accounting,webhooks}/` — placeholders (one comment line or empty `__init__.py`) |

No file under `backend/app/` imports `httpx`, `requests`, `smtplib` or any provider SDK other than `boto3` (document storage). `httpx` is in `backend/requirements.txt` but unused. There is no outbound call to MCA or to any messaging provider.

### Tables

| Table | Key columns (defaults) | Notes |
| --- | --- | --- |
| `mca_connections` | `provider_name`, `environment` (`"PRODUCTION"`), `connection_type` (`"MANUAL"`), `active` (`true`), `account_label`, `external_account_reference`, `configuration_reference`, `notes` | No credential columns; references only |
| `mca_sync_jobs` | `connection_id` (FK SET NULL), `entity_id` (FK SET NULL), `sync_type`, `source` (`"MANUAL"`), `status` (`"PENDING"`), `requested_at`, `started_at`, `completed_at`, `external_reference`, `error_code`, `error_message`, `notes` | |
| `mca_snapshots` | `sync_job_id` (FK CASCADE), `snapshot_type`, `external_reference`, `effective_at`, `summary_json`, `raw_payload_json`, `parsed_status` (`"CAPTURED"`), `document_reference`, `notes` | Raw payload retained for provenance |
| `mca_sync_history` | `sync_job_id` (FK CASCADE), `event_type`, `from_status`, `to_status`, `event_at`, `external_reference`, `notes` | |
| `company_mca_sync_states` / `llp_mca_sync_states` | `entity_id` (FK CASCADE), `sync_status` (`"NOT_SYNCED"`), `last_synced_at`, `last_source`, `last_error`, `external_reference`, `raw_snapshot_json` | `UniqueConstraint("tenant_id", "entity_id")` |
| `integration_connections` | `integration_code`, `integration_name`, `integration_type`, `provider_name`, `base_url`, `api_version`, `credential_reference`, `oauth_connection_reference`, `webhook_reference`, `scopes_json`, `config_json`, `status` (`"DRAFT"`), `enabled` (`false`), `last_connected_at`, `last_sync_at`, `next_sync_at`, `owner_reference`, `error_message`, `notes` | `UniqueConstraint("tenant_id", "integration_code", name="uq_integration_connection_tenant_code")` |
| `integration_runs` | `integration_id` (FK CASCADE), `run_type` (`"SYNC"`), `direction`, `status` (`"PENDING"`), `started_at`, `completed_at`, `request_reference`, `response_reference`, `input_metadata_json`, `result_metadata_json`, `records_processed`, `records_succeeded`, `records_failed`, `error_code`, `error_message`, `external_reference`, `notes` | |
| `integration_history` | `integration_id` (FK CASCADE), `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes` | |

All tables carry an indexed `tenant_id` with CASCADE to `tenants`. Status, type and source columns are free-text strings upper-cased by the routers.

### Endpoints as built

| Method | Path | Behaviour | Write guard |
| --- | --- | --- | --- |
| GET / POST | `/api/v1/mca/connections` | List (`active` filter) / create | membership / `require_admin` |
| PATCH | `/api/v1/mca/connections/{connection_id}` | Update | `require_admin` |
| GET / POST | `/api/v1/mca/sync-jobs` | List (`entity_id`, `sync_type`, ...) / create; connection and entity must belong to the tenant; writes `mca_sync_history` `event_type="SYNC_JOB_CREATED"` | membership / `require_admin` |
| GET / PATCH | `/api/v1/mca/sync-jobs/{job_id}` | Read / update; a status change writes `event_type="SYNC_STATUS_CHANGED"` | membership / `require_admin` |
| GET / POST | `/api/v1/mca/sync-jobs/{job_id}/snapshots` | Snapshots of a job | membership / `require_admin` |
| GET / POST | `/api/v1/mca/sync-jobs/{job_id}/history` | History of a job; manual events allowed | membership / `require_admin` |
| GET | `/api/v1/mca-intelligence/sync-states` | Per entity: sync state plus `changed_fields` where the stored `raw_snapshot_json` differs from the entity master on `COMPARED_FIELDS` (`legal_name`, `cin`, `llpin`, `status`, `roc_jurisdiction`, `authorised_capital`, `paid_up_capital`, `email`, `pan`, `gstin`); reads only | membership |
| GET / PUT | `/api/v1/entities/{entity_id}/mca-sync-state` | Read / upsert the company sync state, including the raw snapshot | membership / `require_company_admin` |
| GET | `/api/v1/entities/{entity_id}/company-master-comparison` | Field-by-field internal vs MCA values with `can_accept` | membership |
| POST | `/api/v1/entities/{entity_id}/company-master-review` | Human decision per field: `ACCEPT_MCA` copies the MCA value into the master, other decisions leave it; every decision appended to `company_master_history` | `require_company_admin` |
| GET / POST | `/api/v1/integrations` | List (`q`, `integration_type`, `provider_name`, `status`, `enabled`) / create; duplicate `integration_code` → 409; writes `integration_history` `INTEGRATION_CREATED` | membership / `require_admin` |
| GET | `/api/v1/integrations/runs` | Tenant-wide runs (declared before the `{integration_id}` route) | membership |
| GET / PATCH | `/api/v1/integrations/{integration_id}` | Read / update; status change writes `INTEGRATION_STATUS_CHANGED` | membership / `require_admin` |
| GET / POST | `/api/v1/integrations/{integration_id}/runs` | Runs of a connection; create writes `INTEGRATION_RUN_CREATED` | membership / `require_admin` |
| GET / POST | `/api/v1/integrations/{integration_id}/history` | History rows | membership / `require_admin` |

`require_admin` accepts `membership_role` in `{owner, admin, superuser}`; `require_company_admin` in `company_master.py` is the equivalent local check.

### What this means in practice

- A "sync job" today is a record that someone has done (or will do) a sync by hand: `source="MANUAL"`, status set through `PATCH`, snapshot JSON pasted or uploaded through `POST .../snapshots`. The `raw_snapshot_json` on the entity sync state can be supplied through `PUT /entities/{id}/mca-sync-state`.
- The review path from snapshot to master is real and enforces human acceptance (platform rule 5), with history rows and the `MasterField` registry in `company_master_service.py` deciding which fields are comparable.
- `integration_runs` counters (`records_processed`, `records_succeeded`, `records_failed`) are supplied by the caller; nothing executes a run.
- Email and SMS have a data side in PR-037 (`communication_messages` with `channel`, `provider_name`, `external_message_reference`, `sent_at`, `delivered_at`, `error_code`) and in `compliance_reminder_history`, but no sender.

## Target design (not built)

### MCA adapter interface (from the master plan, PR-033)

```text
get_company_master()      get_director_master()    get_din_status()
get_kyc_status()          get_charge_data()        get_srn_status()
get_filing_status()       get_public_documents()
```

Proposed placement, matching the placeholder files that already exist:

```text
backend/app/integrations/mca/
  client.py            auth, base URL per mca_connections.environment, retries,
                       rate limiting, correlation id (X-Request-ID) on every call
  adapters/<name>.py   one class per upstream source implementing the interface
  company_master.py    get_company_master → mca_snapshots(snapshot_type=
                       "COMPANY_MASTER") → company_mca_sync_states.raw_snapshot_json
  directors.py         get_director_master / get_din_status / get_kyc_status
  srn.py               get_srn_status / get_filing_status → PR-022 SRN records
  public_documents.py  get_public_documents → PR-034 public_documents
```

Each call creates an `mca_sync_jobs` row (`source="SYSTEM"`), stores the raw payload in `mca_snapshots`, updates the entity sync state and appends `mca_sync_history`; the human review endpoints above remain the only path into the master.

### Other adapters (PR-046)

| Adapter | Target interface | Data side that exists | Status |
| --- | --- | --- | --- |
| Email | `send_email(to, template_version, context)` with delivery callbacks | `communication_messages`, `compliance_reminder_history` | Planned (`integrations/email/` empty) |
| SMS / WhatsApp | `send_message(channel, to, template, context)` | same | Planned (`integrations/sms/` empty) |
| Storage | `put_object`, `get_object`, presigned URLs | Built for documents in `app/services/documents/storage.py`; `integrations/storage/` is empty | Partial — move or re-export behind the adapter package |
| Accounting (Tally and others) | `pull_trial_balance(entity, fy)` into PR-031 financial statements | `integration_connections` with `integration_type`; `TallyIntegrationPage.tsx` is `PendingScreen` | Planned |
| Cloud drives (Google Drive, OneDrive, Dropbox) | import into `documents` with provenance | none | Planned |
| Outbound webhooks | signed POST on domain events (`integration_connections.webhook_reference`) | none beyond the `webhook_reference` string; target design in `docs/api/webhooks.md` | Planned — depends on domain events, see `event-driven-design.md` |

Cross-cutting target items: credential storage outside the database (vault or environment-backed secret references), per-tenant rate limits, retries with `integration_runs.attempt` tracking (column to be added by migration), and worker execution so API requests never block on an external call.

## Related

- Specs: [`../../specs/PR-033-mca-integration/README.md`](../../specs/PR-033-mca-integration/README.md), [`../../specs/PR-046-integrations/README.md`](../../specs/PR-046-integrations/README.md), [`../../specs/PR-007-company-master/README.md`](../../specs/PR-007-company-master/README.md), [`../../specs/PR-022-srn-challan-ack/README.md`](../../specs/PR-022-srn-challan-ack/README.md), [`../../specs/PR-034-public-documents/README.md`](../../specs/PR-034-public-documents/README.md), [`../../specs/PR-037-communications/README.md`](../../specs/PR-037-communications/README.md)
- MCA domain: [`../mca/integration-boundaries.md`](../mca/integration-boundaries.md), [`../mca/mca-v3.md`](../mca/mca-v3.md), [`../mca/srn.md`](../mca/srn.md), [`../api/webhooks.md`](../api/webhooks.md)
- Sibling docs: [`event-driven-design.md`](event-driven-design.md), [`document-engine.md`](document-engine.md), [`backend-architecture.md`](backend-architecture.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
