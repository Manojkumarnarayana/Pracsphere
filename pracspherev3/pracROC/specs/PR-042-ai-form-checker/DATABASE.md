# PR-042-ai-form-checker — DATABASE.md

## 1. Purpose

Schema of the AI Form Checker module as defined by the SQLAlchemy models `backend/app/models/ai_form_check_job.py`, `ai_form_check_issue.py`, `ai_form_check_history.py` and migration `backend/migrations/versions/0042_ai_form_checker.py`. Where model and migration differ, both are stated. Naming follows `backend/app/models/base.py` (`ix_%(column_0_label)s`, `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`, `pk_%(table_name)s`).

---

## 2. Tables

| Table | Model | Rows represent |
| --- | --- | --- |
| `ai_form_check_jobs` | `AiFormCheckJob` | one AI check of one form for one tenant |
| `ai_form_check_issues` | `AiFormCheckIssue` | one field-level finding of a job |
| `ai_form_check_history` | `AiFormCheckHistory` | one append-only event on a job |

All three inherit `TimestampMixin` (`created_at`, `updated_at`, `DateTime(timezone=True)`, Python default `datetime.utcnow`; migration `server_default=now()`).

---

## 3. `ai_form_check_jobs`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK; Python `uuid4` (no server default) |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `entity_id` | UUID | yes | FK `entities.id` ON DELETE SET NULL; indexed |
| `form_code` | String(80) | no | uppercased by router; indexed (migration only) |
| `form_instance_reference` | String(180) | yes | free text; no FK to `mca_form_instances` |
| `source_document_reference` | String(180) | yes | free text; no FK to documents |
| `provider_name` | String(120) | yes | descriptive AI provider |
| `model_name` | String(120) | yes | |
| `ruleset_version` | String(80) | yes | |
| `schema_version` | String(80) | yes | |
| `prompt_version` | String(80) | yes | |
| `status` | String(40) | no | model default `QUEUED`; server default `'QUEUED'`; indexed (migration only); no CHECK |
| `review_status` | String(40) | no | default `PENDING`; no CHECK |
| `total_issues` | Integer | no | default 0; caller-supplied |
| `warning_count` | Integer | no | default 0 |
| `error_count` | Integer | no | default 0 |
| `critical_count` | Integer | no | default 0 |
| `started_at` | DateTime(tz) | yes | |
| `completed_at` | DateTime(tz) | yes | |
| `reviewed_at` | DateTime(tz) | yes | |
| `reviewer_reference` | String(180) | yes | free-text actor |
| `error_message` | Text | yes | |
| `notes` | Text | yes | |
| `created_at` | DateTime(tz) | no | `now()` |
| `updated_at` | DateTime(tz) | no | `now()`; ORM `onupdate` |

Indexes (migration): `ix_ai_form_check_jobs_tenant_id`, `ix_ai_form_check_jobs_entity_id`, `ix_ai_form_check_jobs_form_code`, `ix_ai_form_check_jobs_status`. The model declares `index=True` only on `tenant_id` and `entity_id`.

---

## 4. `ai_form_check_issues`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK; `uuid4` |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `job_id` | UUID | no | FK `ai_form_check_jobs.id` ON DELETE CASCADE; indexed |
| `field_path` | String(220) | yes | e.g. `capital.authorised_capital` |
| `field_label` | String(240) | yes | |
| `rule_code` | String(120) | yes | |
| `rule_reference` | String(220) | yes | |
| `validation_type` | String(80) | yes | uppercased by router |
| `severity` | String(40) | no | default `WARNING`; indexed (migration only); no CHECK |
| `status` | String(40) | no | default `OPEN`; indexed (migration only); no CHECK |
| `current_value` | Text | yes | |
| `expected_rule` | Text | yes | |
| `issue_message` | Text | no | |
| `suggested_correction` | Text | yes | |
| `reviewer_reference` | String(180) | yes | filled from caller on status change if blank |
| `reviewer_notes` | Text | yes | |
| `override_reason` | Text | yes | not required for `OVERRIDDEN` today |
| `created_at`, `updated_at` | DateTime(tz) | no | `now()` |

Indexes (migration): `ix_ai_form_check_issues_tenant_id`, `ix_ai_form_check_issues_job_id`, `ix_ai_form_check_issues_severity`, `ix_ai_form_check_issues_status`.

---

## 5. `ai_form_check_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK; `uuid4` |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE; indexed |
| `job_id` | UUID | no | FK `ai_form_check_jobs.id` ON DELETE CASCADE; indexed |
| `event_type` | String(80) | no | `FORM_CHECK_CREATED`, `FORM_CHECK_STATUS_CHANGED`, `ISSUE_REVIEWED`, or caller value |
| `from_status` | String(40) | yes | |
| `to_status` | String(40) | yes | |
| `event_at` | DateTime(tz) | yes | caller-supplied; router-written rows leave it NULL and rely on `created_at` |
| `related_reference_type` | String(80) | yes | `ISSUE` for review events |
| `related_reference_id` | String(180) | yes | stringified issue id |
| `notes` | Text | yes | override reason or reviewer notes |
| `created_at`, `updated_at` | DateTime(tz) | no | `now()` |

Indexes (migration): `ix_ai_form_check_history_tenant_id`, `ix_ai_form_check_history_job_id`.

---

## 6. Keys and constraints

| Constraint | Table | Definition |
| --- | --- | --- |
| `pk_ai_form_check_jobs` | jobs | `id` |
| `fk_ai_form_check_jobs_tenant_id_tenants` | jobs | `tenant_id → tenants.id` CASCADE |
| `fk_ai_form_check_jobs_entity_id_entities` | jobs | `entity_id → entities.id` SET NULL |
| `pk_ai_form_check_issues` | issues | `id` |
| `fk_ai_form_check_issues_tenant_id_tenants` | issues | CASCADE |
| `fk_ai_form_check_issues_job_id_ai_form_check_jobs` | issues | CASCADE |
| `pk_ai_form_check_history` | history | `id` |
| `fk_ai_form_check_history_tenant_id_tenants` | history | CASCADE |
| `fk_ai_form_check_history_job_id_ai_form_check_jobs` | history | CASCADE |

Constraint names follow the metadata naming convention; the migration passes unnamed `ForeignKeyConstraint`s, so the database names are whatever Alembic derives under that convention. There are no unique constraints and no CHECK constraints.

---

## 7. Tenant isolation

- `tenant_id` is NOT NULL and indexed on all three tables.
- Child rows carry their own `tenant_id` (denormalised from the job) so every query can filter without a join; the router always filters by both `tenant_id` and `job_id`.
- Deleting a tenant cascades to all three tables. Deleting an entity nulls `entity_id` and keeps the job.
- No composite index `(tenant_id, status)` or `(tenant_id, created_at)` exists; the dashboard query filters `tenant_id` then sorts `created_at DESC`.

---

## 8. Status and enum values

Stored as free text. Specified vocabularies (see `SPEC.md` 5.2): job `status` `QUEUED | CHECKING | REVIEW_REQUIRED | PASSED | FAILED | CANCELLED`; `review_status` `PENDING` (+ proposed `IN_REVIEW | APPROVED | REJECTED`); issue `severity` `INFO | WARNING | ERROR | CRITICAL`; issue `status` `OPEN | ACCEPTED | FIXED | OVERRIDDEN | DISMISSED`. Nothing in the schema prevents other values, and values outside this vocabulary are already written: the review page stores issue `status` `RESOLVED` and job `review_status` `REVIEWED`, and a backend test stores `IGNORED`.

---

## 9. History

`ai_form_check_history` is the module's audit trail. It is written by the router on job create, job status change and issue status change, and by callers through `POST .../history`. There is no update or delete route, but nothing at the database level (trigger, revoked UPDATE) makes it immutable. It has no `user_id`.

---

## 10. Integrity gaps

1. `form_instance_reference` / `source_document_reference` are strings — no FK, no referential integrity to `mca_form_instances` or documents.
2. No CHECK constraints on `status`, `review_status`, `severity`, issue `status`.
3. Counts on the job are not derived; they can disagree with issue rows.
4. Model / migration index drift on `form_code`, `status`, `severity`, issue `status` (autogenerate would propose drops).
5. No actor `user_id` on history; `reviewer_reference` is free text.
6. No uniqueness guard against duplicate issues for the same `(job_id, field_path, rule_code)`.
7. `created_at` default is Python `datetime.utcnow` (naive) into a timezone-aware column; the migration's `now()` applies only to rows inserted outside the ORM.

---

## 11. Retention and immutability

- Jobs and history are retained with the tenant; no archival or purge policy exists.
- AI findings are not filing evidence; they may be regenerated. Reviewer decisions and history rows should be treated as audit records and never edited — enforced today only by the absence of routes.
- Proposed (Planned): add `user_id` FK to history, CHECK constraints, FK `form_instance_id → mca_form_instances.id`, FK `validation_run_id → validation_runs.id`, and a database-level block on UPDATE/DELETE of history.
