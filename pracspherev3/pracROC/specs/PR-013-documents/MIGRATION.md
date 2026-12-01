# PR-013-documents — MIGRATION.md

## 1. Purpose

This document records the Alembic migration that creates the PR-013 schema, what its upgrade and downgrade do,
and what further migrations the target specification needs. It was written by reading the migration file on
2026-10-03; the migration was not applied or rolled back during this review.

---

## 2. Revision

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0013_documents.py` |
| Revision ID | `0013_documents` |
| `down_revision` | `0012_financial_year` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Create date in the file header | 2026-10-01 |
| Next revision in the chain | `0014_compliance_engine` (its `down_revision` is `0013_documents`) |

The chain from `0002_authentication` to `0051_release_acceptance` is linear. After it, nine `0052_*` revisions
branch from `0051_release_acceptance` and are merged by `0053_mockscreen_merge`; one of them,
`0052_documents_slice`, creates the document-template tables (see section 10). The migration depends on tables
created by earlier revisions: `tenants`, `users`, `clients`, `entities` and `entity_financial_years`.

---

## 3. Upgrade

`upgrade()` creates three tables and nine indexes, in this order.

### 3.1 `documents`

- 24 columns: `id`, `tenant_id`, `client_id`, `entity_id`, `financial_year_id`, `name`, `category`,
  `document_type`, `module`, `related_reference_type`, `related_reference_id`, `current_version`,
  `signed_status`, `approval_status`, `document_status`, `storage_provider`, `storage_key`, `mime_type`,
  `file_size_bytes`, `uploaded_by_id`, `uploaded_at`, `notes`, `created_at`, `updated_at`.
- Server defaults: `current_version` `'1'`, `signed_status` `'UNSIGNED'`, `approval_status` `'DRAFT'`,
  `document_status` `'ACTIVE'`.
- Foreign keys: `tenant_id → tenants.id` (`CASCADE`), `client_id → clients.id` (`SET NULL`),
  `entity_id → entities.id` (`SET NULL`), `financial_year_id → entity_financial_years.id` (`SET NULL`),
  `uploaded_by_id → users.id` (`SET NULL`).
- Indexes: `ix_documents_tenant_id`, `ix_documents_client_id`, `ix_documents_entity_id`,
  `ix_documents_financial_year_id`.

### 3.2 `document_versions`

- 14 columns: `id`, `tenant_id`, `document_id`, `version_number`, `storage_provider`, `storage_key`,
  `mime_type`, `file_size_bytes`, `checksum`, `created_by_id`, `version_created_at`, `change_notes`,
  `created_at`, `updated_at`.
- Foreign keys: `tenant_id → tenants.id` (`CASCADE`), `document_id → documents.id` (`CASCADE`),
  `created_by_id → users.id` (`SET NULL`).
- Indexes: `ix_document_versions_tenant_id`, `ix_document_versions_document_id`.

### 3.3 `document_requests`

- 15 columns: `id`, `tenant_id`, `client_id`, `entity_id`, `title`, `requested_document_type`, `description`,
  `requested_from_name`, `requested_from_email`, `due_date`, `status`, `priority`, `fulfilled_document_id`,
  `created_at`, `updated_at`.
- Server defaults: `status` `'OPEN'`, `priority` `'NORMAL'`.
- Foreign keys: `tenant_id → tenants.id` (`CASCADE`), `client_id → clients.id` (`SET NULL`),
  `entity_id → entities.id` (`SET NULL`), `fulfilled_document_id → documents.id` (`SET NULL`).
- Indexes: `ix_document_requests_tenant_id`, `ix_document_requests_client_id`, `ix_document_requests_entity_id`.

No unique constraint, check constraint, enum type, trigger or seed data is created. The migration contains no
data statements.

---

## 4. Model and migration agreement

Column names, types, lengths, nullability and foreign keys in the migration match the three model files
(`document.py`, `document_version.py`, `document_request.py`) column for column. Two differences are deliberate
conventions rather than drift:

- The models declare Python-side defaults (`default="UNSIGNED"` and so on); the migration declares the same
  values as server defaults.
- `id`, `created_at` and `updated_at` have Python-side defaults in the models and no server default in the migration.

Whether `alembic revision --autogenerate` reports a difference was not checked.

---

## 5. Downgrade

```python
def downgrade():
    op.drop_table("document_requests")
    op.drop_table("document_versions")
    op.drop_table("documents")
```

The tables are dropped in dependency order (requests and versions before documents). Indexes are removed with
their tables. **Downgrade is destructive**: every document, version and request row of every tenant is lost.
The downgrade does not touch object storage: files uploaded through the upload routes stay in the bucket with no
row pointing at them.

---

## 6. Commands

To be run by the operator; none was run in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic downgrade -1
```

`scripts/runbackend.py` also applies migrations before starting the API. `alembic downgrade -1` steps back one
revision from wherever the database currently is; to remove exactly this revision the database must first be at
`0013_documents`, or the target must be named explicitly (`alembic downgrade 0012_financial_year`), which also
reverts every later revision.

---

## 7. Data backfill

None. The migration creates empty tables and no existing data refers to them.

---

## 8. Rollback and safety notes

1. Take a database backup before any downgrade past this revision; the three tables hold compliance records.
2. Later batches do not hold foreign keys to `documents` (they use free-text references), so no later table
   blocks the drop. That also means a downgrade leaves those text references dangling.
3. Do not edit `0013_documents.py` to change the schema. Every change below needs its own new revision at the
   head of the chain, per the platform rule that all schema change goes through migrations.

---

## 9. Planned follow-up migrations

All `Planned`; none exists. Names are not proposed here because revision IDs are assigned when the work is scheduled.

| Change | Reason | Data step needed |
|---|---|---|
| `file_size_bytes` to `BIGINT` in both tables | Storage totals and range checks (REQ-DOC-DB-006) | Cast existing text; decide how to treat non-numeric values |
| Unique `(document_id, version_number)` | Unambiguous version history (REQ-DOC-DB-004) | Detect and resolve duplicates first |
| Check constraints or lookup tables for status, category and priority | Defined value sets (REQ-DOC-DB-005) | Normalise existing free text |
| Indexes on `uploaded_by_id`, `created_by_id`, `fulfilled_document_id` | PR-055 `INDEX_COVERAGE` findings (REQ-DOC-DB-007) | None |
| Approval, lock and retention columns on `documents` | Approval workflow and evidence immutability | Default existing rows to unlocked |
| `document_history` table | Audit of metadata and status changes (REQ-DOC-AUD-001) | None |
| Folder table and `folder_id` on `documents` | Master-plan item "folders" (REQ-DOC-BE-011) | None |
| Checksum algorithm column; `checksum` and `storage_key` required on versions | Verifiable evidence | Reconcile rows created before object storage existed |

Related: [DATABASE.md](DATABASE.md), [docs/database/migrations.md](../../docs/database/migrations.md).

---

## 10. Later migration in the documents area: `0052_documents_slice`

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0052_documents_slice.py` |
| Revision ID | `0052_documents_slice` |
| `down_revision` | `0051_release_acceptance` |
| Merged by | `0053_mockscreen_merge` (a merge revision with nine parents and empty `upgrade()` / `downgrade()`) |

`upgrade()` creates `document_templates` (unique `uq_document_templates_tenant_code`, indexes
`ix_document_templates_tenant_id`, `ix_document_templates_category`, `ix_document_templates_status`) and
`document_template_versions` (unique `uq_document_template_versions_template_number`, indexes
`ix_document_template_versions_tenant_id`, `ix_document_template_versions_template_id`). The same revision also adds
nullable columns to `regulatory_updates`, `regulatory_update_impacts` and `schemes`, which belong to other modules.
`downgrade()` drops those columns, then the indexes and the two template tables. It does not alter the three
PR-013 tables.
