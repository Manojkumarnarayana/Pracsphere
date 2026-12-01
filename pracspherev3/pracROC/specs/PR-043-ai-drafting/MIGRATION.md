# PR-043-ai-drafting — MIGRATION.md

## 1. Purpose

Describes the Alembic revision that creates the PR-043 schema, what it builds, how it is undone, the commands to apply it and the safety notes for running it against an existing database. Facts are read from the migration file; no migration was run in this review (2026-10-03).

---

## 2. Revision

| Field | Value |
|---|---|
| File | `backend/migrations/versions/0043_ai_drafting.py` |
| Docstring | `PR-043 AI drafting`, Create Date 2026-10-02 |
| `revision` | `0043_ai_drafting` |
| `down_revision` | `0042_ai_form_checker` |
| `branch_labels` / `depends_on` | `None` |
| Revised by | `0044_ai_compliance` (`down_revision = "0043_ai_drafting"`) |

The revision sits in the single feature chain `0002_authentication … 0051_release_acceptance`; later `0052_*` and `0053_mockscreen_merge` revisions exist in the folder and `alembic heads` must still report one head after this revision is applied.

---

## 3. Tables created (`upgrade()`)

Three `op.create_table` calls, in order:

1. `ai_drafting_jobs` — 26 columns (`id`, `tenant_id`, `entity_id`, `drafting_type`, `title`, `template_reference`, `source_reference_type`, `source_reference_id`, `instruction_text`, `context_json`, `variables_json`, `provider_name`, `model_name`, `prompt_version`, `schema_version`, `status`, `review_status`, `started_at`, `completed_at`, `reviewed_at`, `reviewer_reference`, `output_document_reference`, `error_message`, `notes`, `created_at`, `updated_at`).
2. `ai_drafting_versions` — 16 columns (`id`, `tenant_id`, `job_id`, `version_number`, `status`, `generated_text`, `edited_text`, `final_text`, `change_summary`, `editor_reference`, `reviewer_reference`, `document_reference`, `export_reference`, `notes`, `created_at`, `updated_at`).
3. `ai_drafting_history` — 12 columns (`id`, `tenant_id`, `job_id`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes`, `created_at`, `updated_at`).

Server defaults: `status` `'QUEUED'` (jobs), `review_status` `'PENDING'` (jobs), `status` `'GENERATED'` (versions); `created_at` / `updated_at` `now()` on all three. All `id` columns are `postgresql.UUID(as_uuid=True)` primary keys with no server default (the ORM supplies `uuid4`).

No table is altered; no data is written.

---

## 4. Constraints and indexes created

| Object | Table | Definition |
|---|---|---|
| FK (unnamed, convention `fk_ai_drafting_jobs_tenant_id_tenants`) | `ai_drafting_jobs` | `tenant_id → tenants.id ON DELETE CASCADE` |
| FK | `ai_drafting_jobs` | `entity_id → entities.id ON DELETE SET NULL` |
| `ix_ai_drafting_jobs_tenant_id` | `ai_drafting_jobs` | `(tenant_id)` |
| `ix_ai_drafting_jobs_entity_id` | `ai_drafting_jobs` | `(entity_id)` |
| `ix_ai_drafting_jobs_type` | `ai_drafting_jobs` | `(drafting_type)` — not declared in the model |
| `ix_ai_drafting_jobs_status` | `ai_drafting_jobs` | `(status)` — not declared in the model |
| FK | `ai_drafting_versions` | `tenant_id → tenants.id ON DELETE CASCADE` |
| FK | `ai_drafting_versions` | `job_id → ai_drafting_jobs.id ON DELETE CASCADE` |
| `uq_ai_drafting_version_job_number` | `ai_drafting_versions` | `UNIQUE (job_id, version_number)` |
| `ix_ai_drafting_versions_tenant_id` | `ai_drafting_versions` | `(tenant_id)` |
| `ix_ai_drafting_versions_job_id` | `ai_drafting_versions` | `(job_id)` |
| FK | `ai_drafting_history` | `tenant_id → tenants.id ON DELETE CASCADE` |
| FK | `ai_drafting_history` | `job_id → ai_drafting_jobs.id ON DELETE CASCADE` |
| `ix_ai_drafting_history_tenant_id` | `ai_drafting_history` | `(tenant_id)` |
| `ix_ai_drafting_history_job_id` | `ai_drafting_history` | `(job_id)` |

Index names are passed explicitly to `op.create_index`; foreign keys rely on the metadata naming convention at creation time.

---

## 5. Downgrade behaviour

```python
def downgrade():
    op.drop_table("ai_drafting_history")
    op.drop_table("ai_drafting_versions")
    op.drop_table("ai_drafting_jobs")
```

Children are dropped before the parent, so no FK ordering error. Indexes and constraints go with their tables. Downgrade destroys all drafting jobs, versions and history; it cannot be run on a database holding drafts that must be kept.

---

## 6. Commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m alembic current
cd backend && python -m alembic downgrade -1      # from 0043_ai_drafting back to 0042_ai_form_checker
cd backend && python -m alembic upgrade 0043_ai_drafting
```

`scripts/runbackend.py` runs `alembic upgrade head` before starting uvicorn. Not executed in this review.

---

## 7. Data backfill

None required. The tables start empty. If generation is added later with a prompt registry, a follow-up migration may need to backfill `prompt_version` / `schema_version` for existing rows from `NULL` to a sentinel such as `legacy`.

---

## 8. Planned follow-up migrations (not written)

| Change | Why |
|---|---|
| Add `ix_ai_drafting_jobs_type` and `ix_ai_drafting_jobs_status` to the model (`index=True`) or drop them here | Remove model / migration drift so autogenerate stays clean |
| Add `actor_user_id uuid NULL FK users.id` to `ai_drafting_history`; `requested_by_id`, `approved_by_id` to jobs; `edited_by_id`, `approved_by_id`, `approved_at`, `checksum` to versions | Attribute actions to users; lock approved text |
| Add `template_version_id uuid NULL FK document_template_versions.id ON DELETE SET NULL`, `output_document_id uuid NULL FK documents.id ON DELETE SET NULL` | Real provenance instead of strings |
| New table `ai_drafting_job_sources (id, tenant_id, job_id, source_type, source_id, snapshot_json)` | Record which records fed the prompt |
| CHECK constraints or lookup tables for `status`, `review_status`, `drafting_type`, version `status` | Enforce vocabularies |
| Partial unique index `ai_drafting_versions (job_id) WHERE status = 'APPROVED'` | One approved version per job |
| Convert `context_json` / `variables_json` to `jsonb` (`USING ... ::jsonb`, with a pre-check for invalid rows) | Validation and queryability |

Each is a separate reversible revision; none exists today.

---

## 9. Rollback and safety notes

- Upgrade is additive (three new tables) and safe to run on a live database; it takes no locks on existing tables beyond FK creation against `tenants` and `entities`.
- Downgrade is destructive; take a dump of the three tables first if any job exists.
- `ON DELETE CASCADE` from `tenants` means tenant deletion silently removes drafting history; the target design archives instead.
- The two extra indexes are harmless at runtime but will appear as drops in `alembic revision --autogenerate`; do not accept such an autogenerated drop without deciding deliberately.
- `0044_ai_compliance` depends on this revision; downgrading past `0043` requires downgrading `0044` and everything after it first.
