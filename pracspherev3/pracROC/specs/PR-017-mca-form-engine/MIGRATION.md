# PR-017-mca-form-engine — MIGRATION.md

## 1. Purpose

This document describes the Alembic migrations that create the MCA Form Definition Engine schema, how they are reversed, and the follow-up migrations the target specification needs. The migration files were read; they were not applied or reversed in this review.

---

## 2. Revisions

### 2.1 Batch migration

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0017_mca_form_engine.py` |
| Revision ID | `0017_mca_form_engine` |
| `down_revision` | `0016_workflow_tasks` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Docstring | "PR-017 MCA form engine", create date 2026-10-01 |
| Next revision | `0018_validation_engine` (its `down_revision` is `0017_mca_form_engine`) |

The migration alters no existing table.

### 2.2 Later migration that extends this module

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0052_mca_filing_dsc_ext.py` |
| Revision ID | `0052_mca_filing_dsc_ext` |
| `down_revision` | `0051_release_acceptance` |
| Docstring | "MCA slice: form instance attachments, resubmission issues, DSC usage logs", create date 2026-10-03 |
| Relevant to PR-017 | Creates `mca_form_instance_attachments` |
| Not owned by PR-017 | Creates `filing_resubmission_issues` and `dsc_usage_logs`; adds `custodian_name` and `storage_location` to `dsc_certificates` (filing register and DSC batches) |

### 2.3 Migration heads

From `0002` to `0051` the chain is linear. At review time nine revision files declare `down_revision = "0051_release_acceptance"`:

```text
0052_access_team_fields        0052_clients_workspace       0052_compliance_xbrl_validation
0052_directors_txn_transfer    0052_documents_slice         0052_mca_filing_dsc_ext
0052_meetings_records          0052_settings_tenant_settings 0052_shell_notifications
```

`backend/migrations/versions/0053_mockscreen_merge.py` (revision `0053_mockscreen_merge`, create date 2026-10-03) is a merge revision: its `down_revision` is a tuple of all nine `0052_*` revisions and its `upgrade()` and `downgrade()` are empty. By static reading it is the single head, so `alembic upgrade head` is unambiguous. Downgrading `0053_mockscreen_merge` re-opens the nine branches; to remove only `0052_mca_filing_dsc_ext` afterwards, downgrade to a named revision rather than `-1`. These files were being added while this review was written — run `alembic heads` before migrating.

---

## 3. Tables created

By `0017_mca_form_engine`, in creation order:

| # | Table | Columns besides `id`, `tenant_id`, `created_at`, `updated_at` |
|---|---|---|
| 1 | `mca_form_definitions` | `form_code`, `form_name`, `module`, `filing_type`, `description`, `is_active` |
| 2 | `mca_form_versions` | `form_definition_id`, `version_code`, `effective_from`, `effective_to`, `schema_json`, `applicability_json`, `is_current` |
| 3 | `mca_form_fields` | `form_version_id`, `field_key`, `label`, `field_type`, `section`, `sort_order`, `required`, `validation_json`, `binding_path` |
| 4 | `mca_form_attachment_rules` | `form_version_id`, `attachment_code`, `name`, `required`, `condition_json` |
| 5 | `mca_form_signatory_rules` | `form_version_id`, `role_code`, `signatory_type`, `certification_required`, `professional_type`, `rule_json` |
| 6 | `mca_form_instances` | `form_version_id`, `entity_id`, `financial_year_id`, `compliance_item_id`, `instance_reference`, `status`, `data_json`, `notes` |

Server defaults set by `0017`: `is_active` true, `is_current` true, `sort_order` `0`, `required` false (fields and attachment rules), `certification_required` false, `status` `DRAFT`. `id`, `created_at` and `updated_at` have no server default; the ORM supplies them.

By `0052_mca_filing_dsc_ext` (the part relevant here):

| Table | Columns besides `id`, `tenant_id`, `created_at`, `updated_at` |
|---|---|
| `mca_form_instance_attachments` | `form_instance_id`, `attachment_rule_id`, `file_name`, `document_reference`, `status`, `uploaded_at`, `uploaded_by_user_id`, `notes` |

Server defaults set by `0052` on this table: `status` `UPLOADED`; `created_at` and `updated_at` `now()` (its `_timestamps()` helper). `id` has no server default.

Column types and nullability are listed in [DATABASE.md](DATABASE.md).

---

## 4. Constraints created

Primary key on `id` for each table (declared with `primary_key=True`).

Foreign keys (declared with unnamed `sa.ForeignKeyConstraint`):

| Table | Column | References | `ondelete` | Revision |
|---|---|---|---|---|
| all seven | `tenant_id` | `tenants.id` | `CASCADE` | `0017` / `0052` |
| `mca_form_versions` | `form_definition_id` | `mca_form_definitions.id` | `CASCADE` | `0017` |
| `mca_form_fields` | `form_version_id` | `mca_form_versions.id` | `CASCADE` | `0017` |
| `mca_form_attachment_rules` | `form_version_id` | `mca_form_versions.id` | `CASCADE` | `0017` |
| `mca_form_signatory_rules` | `form_version_id` | `mca_form_versions.id` | `CASCADE` | `0017` |
| `mca_form_instances` | `form_version_id` | `mca_form_versions.id` | `RESTRICT` | `0017` |
| `mca_form_instances` | `entity_id` | `entities.id` | `CASCADE` | `0017` |
| `mca_form_instances` | `financial_year_id` | `entity_financial_years.id` | `SET NULL` | `0017` |
| `mca_form_instances` | `compliance_item_id` | `compliance_items.id` | `SET NULL` | `0017` |
| `mca_form_instance_attachments` | `form_instance_id` | `mca_form_instances.id` | `CASCADE` | `0052` |
| `mca_form_instance_attachments` | `attachment_rule_id` | `mca_form_attachment_rules.id` | `CASCADE` | `0052` |
| `mca_form_instance_attachments` | `uploaded_by_user_id` | `users.id` | `SET NULL` | `0052` |

No unique constraint and no check constraint is created by either revision on these tables.

Prerequisite tables come from earlier revisions: `tenants` (`0003_multitenancy`), `entities` (`0006_entity_master`), `entity_financial_years` (`0012_financial_year`), `compliance_items` (`0014_compliance_engine`), and `users` from the authentication batch.

---

## 5. Indexes created

| Index | Table | Column | Revision |
|---|---|---|---|
| `ix_mca_form_definitions_tenant_id` | `mca_form_definitions` | `tenant_id` | `0017` |
| `ix_mca_form_definitions_form_code` | `mca_form_definitions` | `form_code` | `0017` |
| `ix_mca_form_versions_tenant_id` | `mca_form_versions` | `tenant_id` | `0017` |
| `ix_mca_form_versions_form_definition_id` | `mca_form_versions` | `form_definition_id` | `0017` |
| `ix_mca_form_fields_tenant_id` | `mca_form_fields` | `tenant_id` | `0017` |
| `ix_mca_form_fields_form_version_id` | `mca_form_fields` | `form_version_id` | `0017` |
| `ix_mca_form_attachment_rules_tenant_id` | `mca_form_attachment_rules` | `tenant_id` | `0017` |
| `ix_mca_form_attachment_rules_form_version_id` | `mca_form_attachment_rules` | `form_version_id` | `0017` |
| `ix_mca_form_signatory_rules_tenant_id` | `mca_form_signatory_rules` | `tenant_id` | `0017` |
| `ix_mca_form_signatory_rules_form_version_id` | `mca_form_signatory_rules` | `form_version_id` | `0017` |
| `ix_mca_form_instances_tenant_id` | `mca_form_instances` | `tenant_id` | `0017` |
| `ix_mca_form_instances_form_version_id` | `mca_form_instances` | `form_version_id` | `0017` |
| `ix_mca_form_instances_entity_id` | `mca_form_instances` | `entity_id` | `0017` |
| `ix_mca_form_instance_attachments_tenant_id` | `mca_form_instance_attachments` | `tenant_id` | `0052` |
| `ix_mca_form_instance_attachments_form_instance_id` | `mca_form_instance_attachments` | `form_instance_id` | `0052` |
| `ix_mca_form_instance_attachments_attachment_rule_id` | `mca_form_instance_attachments` | `attachment_rule_id` | `0052` |

Sixteen indexes, all single-column and non-unique.

**Drift against the model.** `backend/app/models/mca_form_instance.py` declares `index=True` on `financial_year_id` and `compliance_item_id`. Migration `0017` creates no index for either. A later `alembic revision --autogenerate` would be expected to propose `ix_mca_form_instances_financial_year_id` and `ix_mca_form_instances_compliance_item_id`. The PR-055 report records both columns as `INDEX_COVERAGE` (low) against the `0017` file.

---

## 6. Downgrade behaviour

`0017_mca_form_engine.downgrade()` drops its six tables in reverse dependency order:

```text
mca_form_instances
mca_form_signatory_rules
mca_form_attachment_rules
mca_form_fields
mca_form_versions
mca_form_definitions
```

It does not drop indexes explicitly; they are removed with their tables.

`0052_mca_filing_dsc_ext.downgrade()` drops the two `dsc_certificates` columns, then `dsc_usage_logs` and `filing_resubmission_issues` with their indexes, then the three `mca_form_instance_attachments` indexes and the table itself.

Both downgrades are destructive: definitions, versions, rules, draft instances and attachment records are lost, with no data export.

Order matters. `0017` can only be downgraded once every later revision that references its tables has been downgraded: `0052_mca_filing_dsc_ext` (foreign keys from `mca_form_instance_attachments`), `0021_filing_register` (foreign key from `filing_register`) and `0018_validation_engine` (foreign keys from `form_validation_rules` and `validation_runs`).

---

## 7. Commands

Not executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic current
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0017_mca_form_engine
cd backend && python -m alembic upgrade 0052_mca_filing_dsc_ext
cd backend && python -m alembic downgrade -1
```

`alembic heads` is expected to print `0053_mockscreen_merge` (section 2.3). If it prints more than one revision, `upgrade head` is ambiguous; upgrade to a named revision or to `heads`. From the merge revision, `downgrade -1` does not target `0052_mca_filing_dsc_ext` alone; name the target revision explicitly when downgrading below `0053_mockscreen_merge`.

To inspect the SQL without applying it:

```bash
cd backend && python -m alembic upgrade 0016_workflow_tasks:0017_mca_form_engine --sql
```

---

## 8. Data backfill needs

None for either revision: they create empty tables.

A newly migrated tenant has no form definitions. Seeding is a functional prerequisite for any use of the module, although it is not part of the migrations: run `python scripts/import_forms.py --tenant <slug>` (loader `app/forms/loader.py`), which imports the seeded `form-definitions/company/<FORM>/definition.json` versions (RUN, DIR-3, DIR-12, INC-22, INC-24, INC-32, INC-33, INC-34, INC-35, INC-9, INC-20A, ADT-1, MGT-14 as of 2026-10-03) idempotently.

`0056_recorded_filings` (2026-10-03, owned by PR-021) adds `archived_at`, `archived_by_user_id` and `archive_reason` to `mca_form_instances`; existing rows keep `NULL` (not archived). No backfill.

---

## 9. Planned follow-up migrations

None of these exists. Each must be a new revision, not an edit of `0017` or `0052`.

| Change | Reason | Data precondition |
|---|---|---|
| Indexes on `mca_form_instances.financial_year_id` and `compliance_item_id` | Remove model / migration drift | None |
| Unique `(tenant_id, form_code)` on definitions | One definition per form per tenant | De-duplicate existing rows first |
| Unique `(form_definition_id, version_code)` on versions | Unambiguous versions | De-duplicate first |
| Unique `(form_version_id, field_key)`, `(form_version_id, attachment_code)`, `(form_version_id, role_code)` | No duplicate children | De-duplicate first |
| Check `effective_to IS NULL OR effective_to >= effective_from` | Valid effective periods | Correct invalid rows first |
| Partial unique index on `(form_definition_id) WHERE is_current` | One current version | Resolve multiple current versions first |
| Version lifecycle column and publish metadata | Immutability of published versions | Backfill existing versions as published or draft by decision |
| Provenance columns on versions | Platform rule 9 | Backfill as "manual" |
| `TEXT` → `JSONB` for the six `*_json` columns | Validation and querying | Every existing value must be valid JSON or null; invalid values need a clean-up step |
| Fee-rule table | Master-plan scope | None |
| Instance history table, actor columns | Audit and evidence preservation | Existing rows get no history |
| Constrained `status` on instances and attachment records | Controlled lifecycle | Map existing free-text values |
| Document foreign key on `mca_form_instance_attachments` | Traceable evidence | Map existing `document_reference` strings |

---

## 10. Rollback and safety notes

- Both upgrades are additive for this module; `0017` touches no existing table and `0052` adds two nullable columns to `dsc_certificates`.
- The downgrades delete data. Take a database backup before downgrading any environment that holds real definitions or drafts; see `docs/runbooks/BACKUP_RESTORE.md`.
- `mca_form_instances.entity_id` is `ON DELETE CASCADE`: deleting an entity removes its form instances and their attachment records. Treat entity deletion as a destructive operation for filing preparation data.
- Constraint names for primary and foreign keys are not written in the migrations; if a later revision needs to drop or alter one, read the actual name from the database rather than assuming it.
- Do not edit `0017_mca_form_engine.py` or `0052_mca_filing_dsc_ext.py` after they have been applied anywhere; add a new revision.
