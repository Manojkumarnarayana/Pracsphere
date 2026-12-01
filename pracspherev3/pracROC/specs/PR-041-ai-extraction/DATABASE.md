# PR-041-ai-extraction — DATABASE.md

## 1. Purpose

Column-level description of the three AI extraction tables as defined by the SQLAlchemy models
(`backend/app/models/ai_extraction_job.py`, `ai_extraction_field.py`, `ai_extraction_history.py`) and
the migration `backend/migrations/versions/0041_ai_extraction.py`, with the integrity gaps the target
state must close. Read on 2026-10-03; nothing was applied to a database.

---

## 2. Tables

| Table | Model class | Rows represent |
| --- | --- | --- |
| `ai_extraction_jobs` | `AiExtractionJob` | one extraction attempt on one source document |
| `ai_extraction_fields` | `AiExtractionField` | one proposed key / value of a job with its review state |
| `ai_extraction_history` | `AiExtractionHistory` | one event in a job's life |

All three use `TimestampMixin` from `backend/app/models/base.py` (`created_at`, `updated_at`,
`DateTime(timezone=True)`, Python default `datetime.utcnow`; the migration adds `server_default now()`).

---

## 3. `ai_extraction_jobs`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK, `uuid.uuid4` |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `entity_id` | UUID | yes | FK `entities.id` ON DELETE SET NULL; indexed |
| `extraction_type` | varchar(100) | no | upper-cased by router; free text |
| `source_document_reference` | varchar(180) | no | free text; no FK |
| `source_reference_type` | varchar(80) | yes | |
| `source_reference_id` | varchar(180) | yes | |
| `provider_name` | varchar(120) | yes | provenance |
| `model_name` | varchar(120) | yes | provenance |
| `schema_version` | varchar(80) | yes | provenance |
| `prompt_version` | varchar(80) | yes | provenance |
| `status` | varchar(40) | no | model default `"QUEUED"`, server default `'QUEUED'` |
| `review_status` | varchar(40) | no | model default `"PENDING"`, server default `'PENDING'` |
| `queued_at` | timestamptz | yes | client-supplied |
| `started_at` | timestamptz | yes | client-supplied |
| `completed_at` | timestamptz | yes | client-supplied |
| `reviewed_at` | timestamptz | yes | client-supplied |
| `reviewer_reference` | varchar(180) | yes | free text |
| `error_code` | varchar(80) | yes | |
| `error_message` | text | yes | |
| `notes` | text | yes | |
| `created_at` | timestamptz | no | `now()` |
| `updated_at` | timestamptz | no | `now()`; ORM `onupdate` |

Indexes (migration names): `ix_ai_extraction_jobs_tenant_id`, `ix_ai_extraction_jobs_entity_id`,
`ix_ai_extraction_jobs_status`, `ix_ai_extraction_jobs_review_status`.

---

## 4. `ai_extraction_fields`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE; indexed |
| `job_id` | UUID | no | FK `ai_extraction_jobs.id` CASCADE; indexed |
| `field_key` | varchar(160) | no | unique with `job_id` |
| `field_label` | varchar(240) | yes | |
| `field_type` | varchar(60) | yes | upper-cased by router |
| `extracted_value` | text | yes | AI value; not updatable via API |
| `corrected_value` | text | yes | human value |
| `confidence_score` | numeric(8, 6) | yes | API enforces 0 ≤ x ≤ 1; no CHECK constraint |
| `source_page_reference` | varchar(80) | yes | provenance |
| `source_text_excerpt` | text | yes | provenance; may contain PII |
| `review_status` | varchar(40) | no | default `PENDING` (model and server) |
| `reviewer_reference` | varchar(180) | yes | set to acting user id on review when absent |
| `reviewer_notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Constraints and indexes: `uq_ai_extraction_field_job_key (job_id, field_key)` (declared in both model
and migration), `ix_ai_extraction_fields_tenant_id`, `ix_ai_extraction_fields_job_id`,
`ix_ai_extraction_fields_review_status`.

---

## 5. `ai_extraction_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE; indexed |
| `job_id` | UUID | no | FK `ai_extraction_jobs.id` CASCADE; indexed |
| `event_type` | varchar(80) | no | upper-cased; e.g. `EXTRACTION_JOB_CREATED` |
| `from_status` | varchar(40) | yes | |
| `to_status` | varchar(40) | yes | |
| `event_at` | timestamptz | yes | set only by `update_field` (`FIELD_REVIEWED`) and client POSTs |
| `related_reference_type` | varchar(80) | yes | `FIELD` for review events |
| `related_reference_id` | varchar(180) | yes | field id for review events |
| `notes` | text | yes | field key for review events |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Indexes: `ix_ai_extraction_history_tenant_id`, `ix_ai_extraction_history_job_id`. No actor column.

---

## 6. Keys and Relationships

```text
tenants ──< ai_extraction_jobs ──< ai_extraction_fields
   │              │  entity_id ──> entities (SET NULL)
   │              └──< ai_extraction_history
   └──────────────────────────────┘ (tenant_id on every child, CASCADE)
```

Foreign keys are declared in the migration without explicit names; the metadata naming convention
(`fk_<table>_<column>_<referred table>`) applies to model metadata. No SQLAlchemy `relationship()` is
defined; the router joins by explicit `job_id` filters.

---

## 7. Tenant Isolation

`tenant_id` is present, NOT NULL and indexed on all three tables and is a FK to `tenants` with CASCADE.
Child tables carry their own `tenant_id` rather than relying on the parent's; the router filters on it
in every query and additionally loads the parent job by tenant before listing or inserting children.
Entity references are checked against the tenant on job create.

---

## 8. Status and Enum Values

Stored as `varchar`; no PostgreSQL enum or CHECK constraint. Defaults: job `status = QUEUED`, job and
field `review_status = PENDING`. Intended vocabularies are in `SPEC.md` §5.2. Values written by the
router into `event_type`: `EXTRACTION_JOB_CREATED`, `EXTRACTION_STATUS_CHANGED`, `FIELD_REVIEWED`.

---

## 9. History Table

`ai_extraction_history` is the module's own audit trail. It is append-only by convention (no update or
delete endpoint) but has no database protection against updates, and rows are removed by cascade when
the job or tenant is deleted. There is no central audit log entry (`backend/app/audit/*` placeholders).

---

## 10. Integrity Gaps

| # | Gap | Impact | Target |
| --- | --- | --- | --- |
| 1 | Model / migration drift: `ix_ai_extraction_jobs_status`, `ix_ai_extraction_jobs_review_status`, `ix_ai_extraction_fields_review_status` exist in the migration but the models lack `index=True` | autogenerate would propose dropping them | add `index=True` to the three model columns |
| 2 | `source_document_reference` is free text | provenance cannot be joined to `documents` / `document_versions`; typo-prone | add `source_document_id` UUID FK (`ondelete=RESTRICT`), keep the string for external references |
| 3 | `reviewer_reference` free text on jobs and fields | reviewer identity is unverifiable; root `SECURITY.md` known gap | `reviewer_user_id` FK `users.id` SET NULL |
| 4 | No CHECK on `confidence_score` | out-of-range values possible via SQL / future writers | `CHECK (confidence_score BETWEEN 0 AND 1)` |
| 5 | Free-text statuses and types | invalid lifecycle values; dashboards miscount | CHECK constraints or lookup tables versioned with the extraction schema |
| 6 | History cascades with job | review trail lost on delete | `ondelete=RESTRICT` on `job_id` or soft-delete jobs |
| 7 | No actor on history | system vs. human events indistinguishable | `actor_user_id` column |
| 8 | No mapping of field to master attribute | accepted values cannot be applied with provenance | `mapped_table`, `mapped_column`, `mapped_record_id`, `applied_at`, `applied_by` on fields, or a separate `ai_extraction_field_mappings` table |
| 9 | No composite index `(tenant_id, created_at)` on jobs | list ordered by `created_at desc` scans per tenant | add when pagination lands |

---

## 11. Retention and Immutability

- `extracted_value`, `confidence_score`, `source_page_reference`, `source_text_excerpt` are the
  provenance of a proposal and must never be edited after insert; the API enforces this for
  `extracted_value` only (`confidence_score` is updatable through `AiExtractionFieldUpdate`).
- `source_text_excerpt` and extracted values may hold personal data (names, DIN, PAN, addresses).
  Retention should follow the source document's policy; purge the excerpt when the document is purged.
- No rows are deleted by the application; retention is a target policy, not an implemented one.
