# PR-013-documents — DATABASE.md

## 1. Purpose

This document describes the database schema of PR-013 Document Management as defined by the SQLAlchemy models in
`backend/app/models/` and created by `backend/migrations/versions/0013_documents.py`, and records where that
schema falls short of the target specification. It was written from source on 2026-10-03; no database was inspected.

The schema stores **metadata and a text pointer to a file**. No column holds file bytes: files uploaded through
`POST /documents/upload` and `POST /documents/{document_id}/versions/upload` are written to object storage by
`backend/app/services/documents/storage.py`, and the rows record the key. Nothing in the schema proves that an
object exists behind a `storage_key`; rows registered through the JSON routes may point at nothing.

Section 12 summarises the two document-template tables added after the batch by migration `0052_documents_slice`.

---

## 2. Tables

| Table | Model | File | Rows represent |
|---|---|---|---|
| `documents` | `Document` | `backend/app/models/document.py` | One logical document and its current version pointer |
| `document_versions` | `DocumentVersion` | `backend/app/models/document_version.py` | One recorded revision of a document |
| `document_requests` | `DocumentRequest` | `backend/app/models/document_request.py` | One request for a document the practice does not yet hold |

All rows include `tenant_id`. All three models use `TimestampMixin` (`backend/app/models/base.py`), which adds
`created_at` and `updated_at`. The models are imported in `backend/app/models/__init__.py`.

---

## 3. `documents`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | no | primary key; `uuid.uuid4` set by the model, no server default |
| `tenant_id` | `UUID` | no | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `client_id` | `UUID` | yes | FK `clients.id` `ON DELETE SET NULL`; indexed |
| `entity_id` | `UUID` | yes | FK `entities.id` `ON DELETE SET NULL`; indexed |
| `financial_year_id` | `UUID` | yes | FK `entity_financial_years.id` `ON DELETE SET NULL`; indexed |
| `name` | `VARCHAR(240)` | no | — |
| `category` | `VARCHAR(80)` | no | free text, upper-cased by the router |
| `document_type` | `VARCHAR(100)` | yes | free text |
| `module` | `VARCHAR(80)` | yes | owning module, free text |
| `related_reference_type` | `VARCHAR(80)` | yes | kind of related record (filing, meeting, …), free text |
| `related_reference_id` | `VARCHAR(120)` | yes | identifier of the related record as text; not a foreign key |
| `current_version` | `VARCHAR(20)` | no | server default `'1'` |
| `signed_status` | `VARCHAR(40)` | no | server default `'UNSIGNED'` |
| `approval_status` | `VARCHAR(40)` | no | server default `'DRAFT'` |
| `document_status` | `VARCHAR(40)` | no | server default `'ACTIVE'` |
| `storage_provider` | `VARCHAR(80)` | yes | text label; `S3` on uploaded rows (`storage.STORAGE_PROVIDER`), free text on the JSON path |
| `storage_key` | `VARCHAR(500)` | yes | server-generated `tenants/<tenant>/documents/<id>/v<n>-<hex>/<file>` on upload; free text on the JSON path; not unique |
| `mime_type` | `VARCHAR(120)` | yes | content type declared by the client (upload) or body value (JSON) |
| `file_size_bytes` | `VARCHAR(40)` | yes | **text**; server byte count on upload, caller-supplied on the JSON path |
| `uploaded_by_id` | `UUID` | yes | FK `users.id` `ON DELETE SET NULL`; **not indexed** |
| `uploaded_at` | `TIMESTAMPTZ` | yes | server time on upload; caller-supplied on the JSON path |
| `notes` | `TEXT` | yes | — |
| `created_at` | `TIMESTAMPTZ` | no | `datetime.utcnow` set by the model; no server default |
| `updated_at` | `TIMESTAMPTZ` | no | `datetime.utcnow` on insert and update, set by the model |

---

## 4. `document_versions`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | no | primary key; `uuid.uuid4` set by the model |
| `tenant_id` | `UUID` | no | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `document_id` | `UUID` | no | FK `documents.id` `ON DELETE CASCADE`; indexed |
| `version_number` | `VARCHAR(20)` | no | server-assigned by `next_version_number` on upload; caller text on the JSON path; not unique per document |
| `storage_provider` | `VARCHAR(80)` | yes | — |
| `storage_key` | `VARCHAR(500)` | yes | fresh key per upload; not unique, so JSON rows may share a key |
| `mime_type` | `VARCHAR(120)` | yes | — |
| `file_size_bytes` | `VARCHAR(40)` | yes | text |
| `checksum` | `VARCHAR(160)` | yes | SHA-256 hex computed on upload; caller-supplied on the JSON path (null on its initial version); algorithm not recorded |
| `created_by_id` | `UUID` | yes | FK `users.id` `ON DELETE SET NULL`; **not indexed** |
| `version_created_at` | `TIMESTAMPTZ` | yes | server time on upload; caller-supplied on the JSON path |
| `change_notes` | `TEXT` | yes | `"Initial version"` for the row created with the document |
| `created_at` | `TIMESTAMPTZ` | no | set by the model |
| `updated_at` | `TIMESTAMPTZ` | no | set by the model |

---

## 5. `document_requests`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | no | primary key; `uuid.uuid4` set by the model |
| `tenant_id` | `UUID` | no | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `client_id` | `UUID` | yes | FK `clients.id` `ON DELETE SET NULL`; indexed |
| `entity_id` | `UUID` | yes | FK `entities.id` `ON DELETE SET NULL`; indexed |
| `title` | `VARCHAR(240)` | no | — |
| `requested_document_type` | `VARCHAR(120)` | yes | free text |
| `description` | `TEXT` | yes | — |
| `requested_from_name` | `VARCHAR(220)` | yes | personal data |
| `requested_from_email` | `VARCHAR(320)` | yes | personal data; format not validated |
| `due_date` | `DATE` | yes | — |
| `status` | `VARCHAR(40)` | no | server default `'OPEN'` |
| `priority` | `VARCHAR(40)` | no | server default `'NORMAL'` |
| `fulfilled_document_id` | `UUID` | yes | FK `documents.id` `ON DELETE SET NULL`; **not indexed** |
| `created_at` | `TIMESTAMPTZ` | no | set by the model |
| `updated_at` | `TIMESTAMPTZ` | no | set by the model |

The table has no `created_by_id`, no `requested_by_id` and no financial-year link.

---

## 6. Keys, constraints and indexes

Foreign keys:

| Table | Column | References | `ondelete` |
|---|---|---|---|
| `documents` | `tenant_id` | `tenants.id` | `CASCADE` |
| `documents` | `client_id` | `clients.id` | `SET NULL` |
| `documents` | `entity_id` | `entities.id` | `SET NULL` |
| `documents` | `financial_year_id` | `entity_financial_years.id` | `SET NULL` |
| `documents` | `uploaded_by_id` | `users.id` | `SET NULL` |
| `document_versions` | `tenant_id` | `tenants.id` | `CASCADE` |
| `document_versions` | `document_id` | `documents.id` | `CASCADE` |
| `document_versions` | `created_by_id` | `users.id` | `SET NULL` |
| `document_requests` | `tenant_id` | `tenants.id` | `CASCADE` |
| `document_requests` | `client_id` | `clients.id` | `SET NULL` |
| `document_requests` | `entity_id` | `entities.id` | `SET NULL` |
| `document_requests` | `fulfilled_document_id` | `documents.id` | `SET NULL` |

Indexes created by the migration (all single-column, non-unique):

```text
ix_documents_tenant_id            documents(tenant_id)
ix_documents_client_id            documents(client_id)
ix_documents_entity_id            documents(entity_id)
ix_documents_financial_year_id    documents(financial_year_id)
ix_document_versions_tenant_id    document_versions(tenant_id)
ix_document_versions_document_id  document_versions(document_id)
ix_document_requests_tenant_id    document_requests(tenant_id)
ix_document_requests_client_id    document_requests(client_id)
ix_document_requests_entity_id    document_requests(entity_id)
```

Unique constraints: none. Check constraints: none.

Primary-key and foreign-key constraints are declared in the migration without explicit names. Their final names
depend on the naming convention in `backend/app/models/base.py` being applied through `target_metadata` in
`backend/migrations/env.py`; the resulting names were not inspected in a database.

---

## 7. Tenant isolation

Every table has a non-null, indexed `tenant_id` with `ON DELETE CASCADE` to `tenants`. Every statement in
`backend/app/api/v1/documents.py` filters on it. The database itself does not enforce that a child row and its
parent share a tenant: `document_versions.tenant_id` is independent of the parent document's `tenant_id`, and
`document_requests.fulfilled_document_id` may reference a document of another tenant. There is no composite
foreign key and no row-level security policy.

---

## 8. Status and enumerated values

No column is an enum type and none has a check constraint. The values that the code defines are the defaults:

| Column | Default | Other values seen in the frontend |
|---|---|---|
| `documents.signed_status` | `UNSIGNED` | `SIGNED` |
| `documents.approval_status` | `DRAFT` | `PENDING`, `APPROVED` |
| `documents.document_status` | `ACTIVE` | none |
| `documents.category` | — | `COMPANY`, `FILING`, `MEETING`, `FINANCIAL`, `DIRECTOR`, `SHAREHOLDER`, `GENERATED` |
| `document_requests.status` | `OPEN` | `RECEIVED`, `COMPLETED`, `OVERDUE` |
| `document_requests.priority` | `NORMAL` | none |

---

## 9. History tables

There is no history table for `documents` or `document_requests`. `document_versions` records file revisions
only; a change to the name, category, links or any status field overwrites the previous value and leaves no trace
other than `updated_at`. There is no central audit-log table written by this module.

---

## 10. Integrity gaps

1. No unique constraint on `(document_id, version_number)` — REQ-DOC-DB-004.
2. Status, category and priority columns are unconstrained text — REQ-DOC-DB-005.
3. `file_size_bytes` is `VARCHAR(40)` in both tables, so sizes cannot be summed or compared — REQ-DOC-DB-006.
4. `uploaded_by_id`, `created_by_id` and `fulfilled_document_id` are foreign keys without an index
   (three `INDEX_COVERAGE` findings, severity low, in `docs/audits/pr055-database-integrity.md`) — REQ-DOC-DB-007.
5. No composite index for the common list query (`tenant_id` with `created_at`, `category` or `entity_id`), and
   no index supporting the `ILIKE` search.
6. `storage_key` is neither unique nor required; a document or version may have no pointer at all.
7. `checksum` is optional and its algorithm is not stored.
8. `related_reference_id` is text, so the link to a filing or meeting has no referential integrity.
9. Nothing ties the financial year to the entity, or the entity to the client, on the same row.
10. No approver, approval time, lock flag, retention date or folder column exists.
11. `created_at` / `updated_at` have no server default; a row inserted outside the ORM must supply them.

---

## 11. Retention and immutability

- No route deletes a document, version or request, so rows are retained by default.
- Deleting a document row in the database cascades to all its version rows; deleting a tenant cascades to all
  three tables. Evidence therefore depends on these parents never being hard-deleted.
- Deleting a client, entity, financial year or user sets the reference to null and keeps the document.
- Version rows are not updated by any handler, but no trigger or constraint prevents an update.
- The file itself is outside the schema. The upload paths write each version under a fresh key and record a
  SHA-256 checksum, but nothing verifies the checksum later, the bucket has no object lock, and the JSON paths can
  record any key; the "never overwrite filing evidence" rule therefore cannot be enforced at this layer alone.
- Deleting rows (by downgrade or cascade) does not remove the stored objects.
- Retention periods for statutory records must come from versioned compliance rules, not from this schema, and
  must be verified against current MCA notifications before use.

Target schema changes (all `Planned`, each requiring a new migration): integer `file_size_bytes`, unique
`(document_id, version_number)`, check constraints or lookup tables for statuses, indexes on the three unindexed
foreign keys, approval and lock columns, a `document_history` table, a folder table and a tenant-consistent
reference for `fulfilled_document_id`. See [MIGRATION.md](MIGRATION.md).

---

## 12. Related tables added after the batch: document templates

Migration `backend/migrations/versions/0052_documents_slice.py` (revision `0052_documents_slice`) created two
tenant-owned tables used by `backend/app/api/v1/document_templates.py`. They are not referenced by the three
PR-013 tables.

`document_templates` (`backend/app/models/document_template.py`):

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | no | primary key |
| `tenant_id` | `UUID` | no | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `template_code` | `VARCHAR(60)` | no | unique per tenant (`uq_document_templates_tenant_code`) |
| `name` | `VARCHAR(240)` | no | — |
| `category` | `VARCHAR(40)` | no | indexed; validated against `TEMPLATE_CATEGORIES` in the schema |
| `module` | `VARCHAR(80)` | yes | — |
| `entity_type` | `VARCHAR(50)` | yes | — |
| `description` | `TEXT` | yes | — |
| `status` | `VARCHAR(40)` | no | server default `'DRAFT'`; indexed; router uses `DRAFT`, `PUBLISHED`, `ARCHIVED` |
| `draft_body` | `TEXT` | no | server default `''` |
| `has_unpublished_changes` | `BOOLEAN` | no | server default `true` |
| `current_version_number` | `INTEGER` | yes | — |
| `effective_date` | `DATE` | yes | — |
| `published_at` | `TIMESTAMPTZ` | yes | — |
| `owner_id`, `created_by_id`, `updated_by_id` | `UUID` | yes | FK `users.id` `ON DELETE SET NULL`; not indexed |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | no | server default `now()` |

`document_template_versions` (`backend/app/models/document_template_version.py`):

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | no | primary key |
| `tenant_id` | `UUID` | no | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `template_id` | `UUID` | no | FK `document_templates.id` `ON DELETE CASCADE`; indexed |
| `version_number` | `INTEGER` | no | unique per template (`uq_document_template_versions_template_number`) |
| `name` | `VARCHAR(240)` | no | snapshot at publish |
| `body` | `TEXT` | no | snapshot at publish |
| `checksum` | `VARCHAR(64)` | no | SHA-256 of the body |
| `effective_date` | `DATE` | yes | — |
| `change_notes` | `TEXT` | yes | — |
| `published_by_id` | `UUID` | yes | FK `users.id` `ON DELETE SET NULL`; not indexed |
| `published_at` | `TIMESTAMPTZ` | no | — |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | no | server default `now()` |

Indexes: `ix_document_templates_tenant_id`, `ix_document_templates_category`, `ix_document_templates_status`,
`ix_document_template_versions_tenant_id`, `ix_document_template_versions_template_id`. No handler updates or
deletes a template version row. The PR-055 report lists the unindexed user foreign keys of `0052_documents_slice.py`
as low `INDEX_COVERAGE` findings.
