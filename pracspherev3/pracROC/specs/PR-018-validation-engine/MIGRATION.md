# PR-018-validation-engine — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration that creates the validation schema: its position in the revision chain, what `upgrade()` creates, what `downgrade()` removes, and the safety notes for applying or reverting it. The migration file was read; it was not run in this review.

---

## 2. Revision

| Item | Value |
| --- | --- |
| File | `backend/migrations/versions/0018_validation_engine.py` |
| Revision ID | `0018_validation_engine` |
| `down_revision` (previous) | `0017_mca_form_engine` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Create date in the docstring | 2026-10-01 |
| Next revision | `0019_annual_filing` (its `down_revision` is `0018_validation_engine`) |

The chain is linear at this point: `0017_mca_form_engine → 0018_validation_engine → 0019_annual_filing`.

---

## 3. Prerequisites

`upgrade()` creates foreign keys to tables from earlier revisions, which must already exist:

| Referenced table | Created by |
| --- | --- |
| `tenants` | `0003_multitenancy` (PR-003) |
| `mca_form_versions` | `0017_mca_form_engine` (PR-017) |
| `mca_form_instances` | `0017_mca_form_engine` (PR-017) |

---

## 4. Tables created

`upgrade()` creates four tables in dependency order.

| Order | Table | Columns |
| --- | --- | --- |
| 1 | `validation_rules` | `id`, `tenant_id`, `code`, `name`, `rule_type`, `severity`, `field_key`, `expression_json`, `message`, `blocking`, `is_active`, `created_at`, `updated_at` |
| 2 | `form_validation_rules` | `id`, `tenant_id`, `form_version_id`, `validation_rule_id`, `sort_order`, `created_at`, `updated_at` |
| 3 | `validation_runs` | `id`, `tenant_id`, `form_instance_id`, `run_status`, `readiness_status`, `error_count`, `warning_count`, `info_count`, `started_at`, `completed_at`, `created_at`, `updated_at` |
| 4 | `validation_results` | `id`, `tenant_id`, `validation_run_id`, `validation_rule_id`, `field_key`, `severity`, `code`, `message`, `details_json`, `blocking`, `resolved`, `created_at`, `updated_at` |

No existing table is altered. Column types and nullability are in [DATABASE.md](DATABASE.md).

Server defaults set by the migration:

| Table | Column | Server default |
| --- | --- | --- |
| `validation_rules` | `severity` | `'ERROR'` |
| `validation_rules` | `blocking`, `is_active` | `true` |
| `form_validation_rules` | `sort_order` | `0` |
| `validation_runs` | `run_status` | `'COMPLETED'` |
| `validation_runs` | `readiness_status` | `'NOT_READY'` |
| `validation_runs` | `error_count`, `warning_count`, `info_count` | `0` |
| `validation_results` | `blocking`, `resolved` | `false` |

`id`, `created_at` and `updated_at` have no server default; the ORM supplies them.

---

## 5. Constraints and indexes created

Foreign keys (declared with `sa.ForeignKeyConstraint`, without explicit names):

| Table | Column | References | On delete |
| --- | --- | --- | --- |
| `validation_rules` | `tenant_id` | `tenants.id` | `CASCADE` |
| `form_validation_rules` | `tenant_id` | `tenants.id` | `CASCADE` |
| `form_validation_rules` | `form_version_id` | `mca_form_versions.id` | `CASCADE` |
| `form_validation_rules` | `validation_rule_id` | `validation_rules.id` | `CASCADE` |
| `validation_runs` | `tenant_id` | `tenants.id` | `CASCADE` |
| `validation_runs` | `form_instance_id` | `mca_form_instances.id` | `CASCADE` |
| `validation_results` | `tenant_id` | `tenants.id` | `CASCADE` |
| `validation_results` | `validation_run_id` | `validation_runs.id` | `CASCADE` |
| `validation_results` | `validation_rule_id` | `validation_rules.id` | `SET NULL` |

Indexes (explicit names, created with `op.create_index`):

```text
ix_validation_rules_tenant_id
ix_validation_rules_code
ix_form_validation_rules_tenant_id
ix_form_validation_rules_form_version_id
ix_form_validation_rules_validation_rule_id
ix_validation_runs_tenant_id
ix_validation_runs_form_instance_id
ix_validation_results_tenant_id
ix_validation_results_validation_run_id
ix_validation_results_validation_rule_id
```

The migration creates no unique constraint and no check constraint. The ten index names match what the models' `index=True` columns produce under the naming convention in `backend/app/models/base.py` (`ix_%(column_0_label)s`), so model metadata and migration agree on indexes by reading. This was not confirmed with `alembic check` or autogenerate.

---

## 6. Downgrade behaviour

`downgrade()` drops the four tables in reverse dependency order:

```python
def downgrade():
    op.drop_table("validation_results")
    op.drop_table("validation_runs")
    op.drop_table("form_validation_rules")
    op.drop_table("validation_rules")
```

It does not call `op.drop_index`; the indexes are removed together with their tables. Downgrading deletes every validation rule, link, run and finding. There is no data export step.

---

## 7. Commands

Not executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0018_validation_engine
cd backend && python -m alembic downgrade -1
cd backend && python -m alembic downgrade 0017_mca_form_engine
```

`alembic downgrade -1` reverts this revision only when the database is at `0018_validation_engine`. On a database at a later head, downgrade to `0017_mca_form_engine` passes through every later revision first.

---

## 8. Data backfill

None is needed to apply this revision: all four tables are new and start empty. The batch seeds no rules. Until rules are created through the API, every tenant has an empty rule set.

Future revisions that close the integrity gaps will need backfill or clean-up first:

| Planned change | Preparation required |
| --- | --- |
| Unique `(tenant_id, code)` on `validation_rules` | Find and merge or rename duplicate codes |
| Unique `(form_version_id, validation_rule_id)` on `form_validation_rules` | Remove duplicate links |
| Check constraints or enums on `severity`, `run_status`, `readiness_status` | Normalise existing values to the approved vocabulary |
| Actor columns (`created_by`, …) as `NOT NULL` | Add as nullable, backfill where known, or accept null for legacy rows |
| `JSONB` for `expression_json`, `details_json` | Validate and convert existing text; decide how to treat invalid rows |
| `RESTRICT` instead of `CASCADE` on instance and version foreign keys | None for data; review delete paths in PR-017 |

Each of these must be a new migration. Revision `0018_validation_engine` must not be edited once it has been applied to a shared environment.

---

## 9. Rollback and safety notes

- Applying the revision is additive and does not touch existing tables.
- Reverting it is destructive for validation data. Take a database backup before downgrading any environment that holds runs or findings that belong to a filed form.
- No later migration references these four tables: a text search of `backend/migrations/versions/` finds the table names only in `0018_validation_engine.py` (`0052_compliance_xbrl_validation.py` creates the separate `xbrl_validation_runs` and `xbrl_validation_results` tables and has no foreign key to these), and in `backend/app` only `validation.py`, the four model files and their imports in `models/__init__.py` use them. This was established by searching source, not by inspecting a database.
- The cascades mean that a tenant delete, a form-version delete or a form-instance delete in production removes validation rows without a separate confirmation.
