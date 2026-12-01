# PR-033-mca-integration — DATABASE.md

## 1. Purpose

Schema reference for the four tables created by `backend/migrations/versions/0033_mca_integration.py` and mapped by `backend/app/models/mca_connection.py`, `mca_sync_job.py`, `mca_snapshot.py`, `mca_sync_history.py`, with their keys, indexes, status values and integrity gaps as of 2026-10-03.

---

## 2. Table list

| Table | Model class | Purpose | Rows per |
| --- | --- | --- | --- |
| `mca_connections` | `McaConnection` | Tenant's profile for an MCA data source | tenant |
| `mca_sync_jobs` | `McaSyncJob` | One request for MCA data, optionally for an entity | tenant, connection?, entity? |
| `mca_snapshots` | `McaSnapshot` | Payload captured by a job | sync job |
| `mca_sync_history` | `McaSyncHistory` | Event / status transition on a job | sync job |

All four use `TimestampMixin` from `backend/app/models/base.py`: ORM default `datetime.utcnow`, migration `server_default=now()`, `DateTime(timezone=True)`.

---

## 3. `mca_connections`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | uuid | no | PK; ORM `uuid.uuid4` |
| `tenant_id` | uuid | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `provider_name` | varchar(120) | no | free text |
| `environment` | varchar(40) | no | `'PRODUCTION'` (server + ORM default) |
| `connection_type` | varchar(60) | no | `'MANUAL'` |
| `active` | boolean | no | `true` |
| `account_label` | varchar(180) | yes | |
| `external_account_reference` | varchar(180) | yes | reference to an externally held account; masked in API responses |
| `configuration_reference` | varchar(180) | yes | reference to externally held configuration/secret (e.g. vault path); masked in API responses |
| `notes` | text | yes | |
| `created_at` | timestamptz | no | `now()` |
| `updated_at` | timestamptz | no | `now()`; ORM `onupdate` |

Index: `ix_mca_connections_tenant_id (tenant_id)`.

---

## 4. `mca_sync_jobs`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | uuid | no | PK |
| `tenant_id` | uuid | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `connection_id` | uuid | yes | FK `mca_connections.id` ON DELETE SET NULL; indexed |
| `entity_id` | uuid | yes | FK `entities.id` ON DELETE SET NULL; indexed |
| `sync_type` | varchar(80) | no | upper-cased by router |
| `source` | varchar(40) | no | `'MANUAL'` |
| `status` | varchar(40) | no | `'PENDING'` |
| `requested_at` | timestamptz | yes | client-supplied |
| `started_at` | timestamptz | yes | |
| `completed_at` | timestamptz | yes | |
| `external_reference` | varchar(180) | yes | provider job / request id |
| `error_code` | varchar(80) | yes | |
| `error_message` | text | yes | |
| `notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Indexes: `ix_mca_sync_jobs_tenant_id (tenant_id)`, `ix_mca_sync_jobs_connection_id (connection_id)`, `ix_mca_sync_jobs_entity_id (entity_id)`.

---

## 5. `mca_snapshots`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | uuid | no | PK |
| `tenant_id` | uuid | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `sync_job_id` | uuid | no | FK `mca_sync_jobs.id` ON DELETE CASCADE; indexed |
| `snapshot_type` | varchar(80) | no | upper-cased |
| `external_reference` | varchar(180) | yes | |
| `effective_at` | timestamptz | yes | "as at" time of the MCA data |
| `summary_json` | text | yes | parsed summary, JSON as text (not `jsonb`) |
| `raw_payload_json` | text | yes | raw provider payload, JSON as text |
| `parsed_status` | varchar(40) | no | `'CAPTURED'` |
| `document_reference` | varchar(180) | yes | pointer to a stored document (free text; no FK to `documents`) |
| `notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Indexes: `ix_mca_snapshots_tenant_id (tenant_id)`, `ix_mca_snapshots_sync_job_id (sync_job_id)`.

---

## 6. `mca_sync_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | uuid | no | PK |
| `tenant_id` | uuid | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `sync_job_id` | uuid | no | FK `mca_sync_jobs.id` ON DELETE CASCADE; indexed |
| `event_type` | varchar(80) | no | router writes `SYNC_JOB_CREATED`, `SYNC_STATUS_CHANGED`; manual rows any value, upper-cased |
| `from_status` | varchar(40) | yes | |
| `to_status` | varchar(40) | yes | |
| `event_at` | timestamptz | yes | **left null by the automatic writes**; only `created_at` records the time |
| `external_reference` | varchar(180) | yes | copied from the job on automatic writes |
| `notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Indexes: `ix_mca_sync_history_tenant_id (tenant_id)`, `ix_mca_sync_history_sync_job_id (sync_job_id)`.

---

## 7. Keys, constraints and naming

- Primary keys: `id` on every table; the migration passes `primary_key=True` without an explicit name.
- Foreign keys are declared in the migration with `sa.ForeignKeyConstraint([...], [...], ondelete=...)` and no explicit `name`. Because `backend/migrations/env.py` passes `target_metadata = Base.metadata`, Alembic applies the `NAMING_CONVENTION` from `base.py` when it builds these tables, which would give names such as `pk_mca_connections` and `fk_mca_sync_jobs_tenant_id_tenants`. This was not verified at runtime; inspect with `\d mca_sync_jobs` before relying on a constraint name.
- Index names are explicit in the migration (`ix_<table>_<column>`, listed per table above) and match the ORM `index=True` declarations.
- No `UniqueConstraint`, no `CheckConstraint`, no composite indexes.

---

## 8. Tenant isolation

`tenant_id` is present, non-null and single-column indexed on all four tables. Child rows (`mca_snapshots`, `mca_sync_history`) duplicate `tenant_id` rather than inheriting it through `sync_job_id`, and the router filters on both `tenant_id` and `sync_job_id`. Tenant deletion cascades everywhere. No row-level security policy exists (none exists anywhere in the project).

---

## 9. Status and enum values

| Column | Fixed in code | Target vocabulary (not enforced; values beyond the code defaults and the original PR-033 sync-type / source lists are proposals, see SPEC.md section 5) |
| --- | --- | --- |
| `mca_connections.environment` | default `PRODUCTION` | `PRODUCTION`, `SANDBOX` |
| `mca_connections.connection_type` | default `MANUAL` | `MANUAL`, `API`, `IMPORT` |
| `mca_sync_jobs.sync_type` | — | `MASTER_DATA`, `SIGNATORIES`, `CHARGES`, `DIN`, `PUBLIC_DOCUMENTS`, `FILING_STATUS`, `OTHER` |
| `mca_sync_jobs.source` | default `MANUAL` | `MANUAL`, `IMPORT`, `API`, `PORTAL_SYNC` |
| `mca_sync_jobs.status` | default `PENDING`; UI colours `COMPLETED`, `FAILED` | `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED` |
| `mca_snapshots.parsed_status` | default `CAPTURED` | `CAPTURED`, `PARSED`, `REVIEW_REQUIRED`, `APPLIED`, `REJECTED` |
| `mca_sync_history.event_type` | `SYNC_JOB_CREATED`, `SYNC_STATUS_CHANGED` | plus manual events |

All are `varchar`, not PostgreSQL enums; no check constraints.

---

## 10. History tables

`mca_sync_history` is the module's own append-only trail (no central audit log exists in the project; `backend/app/audit/*` are placeholders). It records the job id, event type, from/to status and an optional note but **not the acting user**. There is no history table for `mca_connections`.

---

## 11. Integrity gaps

1. Free-text statuses (section 9) — no `CHECK` or enum.
2. `mca_sync_history` lacks `actor_user_id` (FK `users.id`) and leaves `event_at` null on automatic writes.
3. `mca_snapshots.document_reference` is text, not an FK to `documents.id` (PR-013), so evidence linkage cannot be enforced.
4. `summary_json` / `raw_payload_json` are `text`; `jsonb` would allow validation and indexing of `summary_json` keys used by comparison views.
5. No unique constraint prevents duplicate active connections for the same `provider_name` + `environment` in a tenant.
6. No composite index `(tenant_id, created_at)` or `(tenant_id, status)` behind the dashboard queries.
7. `mca_sync_jobs.connection_id` SET NULL on connection delete loses which provider produced the job; a soft `active=false` is the only safe path and nothing enforces it.
8. `requested_at` is client-supplied and nullable; the UI shows a blank when omitted.

---

## 12. Retention and immutability

- Snapshots are evidence of what MCA reported at `effective_at`; the API has no update/delete route, but nothing at database level (trigger, revoked `UPDATE`/`DELETE`) prevents modification. Target: treat `mca_snapshots` as insert-only and keep them for the statutory record period defined by the compliance rules of the consuming module.
- Deleting a sync job cascades to its snapshots and history; a target rule should forbid deleting jobs that have snapshots referenced by `public_documents.mca_sync_job_id` (PR-034) or by an applied master value.
- `raw_payload_json` may contain director PII (DIN, addresses); a retention policy is not defined.
