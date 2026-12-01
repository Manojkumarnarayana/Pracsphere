# PR-028-share-certificates — DATABASE.md

## 1. Purpose

This document describes the database schema of PR-028 Share Certificates as defined by the SQLAlchemy
models and the Alembic migration, and records the integrity gaps against the target specification.
Sources: `backend/app/models/share_certificate.py`, `backend/app/models/share_certificate_history.py`,
`backend/migrations/versions/0028_share_certificates.py`. The migration was read, not executed.

---

## 2. Tables

| Table | Model | Purpose |
|---|---|---|
| `share_certificates` | `ShareCertificate` | one row per share certificate |
| `share_certificate_history` | `ShareCertificateHistory` | activity history of a certificate |

All rows are tenant scoped: both tables carry a non-null `tenant_id`.
Both models use `TimestampMixin` (`backend/app/models/base.py`), which supplies `created_at` and `updated_at`.

---

## 3. Table `share_certificates`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | no | primary key; Python default `uuid.uuid4`; no server default |
| `tenant_id` | `UUID` | no | FK `tenants.id`, indexed |
| `entity_id` | `UUID` | no | FK `entities.id`, indexed |
| `capital_profile_id` | `UUID` | no | FK `share_capital_profiles.id`, indexed |
| `share_class_id` | `UUID` | no | FK `share_classes.id`, indexed |
| `holder_name` | `String(240)` | no | free text |
| `holder_reference_type` | `String(80)` | yes | free text; not a foreign key |
| `holder_reference_id` | `String(120)` | yes | free text; not a foreign key |
| `certificate_number` | `String(100)` | no | unique with `tenant_id`, `entity_id` |
| `folio_number` | `String(100)` | yes | free text |
| `number_of_shares` | `Numeric(20, 4)` | no | no check constraint |
| `distinctive_from` | `String(100)` | yes | free text |
| `distinctive_to` | `String(100)` | yes | free text |
| `issue_date` | `Date` | yes | |
| `cancellation_date` | `Date` | yes | |
| `certificate_type` | `String(60)` | no | model default and server default `ORIGINAL` |
| `status` | `String(40)` | no | model default and server default `ISSUED` |
| `source_transaction_id` | `UUID` | yes | FK `share_capital_transactions.id`; not indexed |
| `source_reference_type` | `String(80)` | yes | free text |
| `source_reference_id` | `String(120)` | yes | free text |
| `document_reference` | `String(160)` | yes | free text; not a foreign key to a document table |
| `notes` | `Text` | yes | |
| `created_at` | `DateTime(timezone=True)` | no | Python default `datetime.utcnow`; no server default |
| `updated_at` | `DateTime(timezone=True)` | no | Python default and `onupdate` `datetime.utcnow`; no server default |

---

## 4. Table `share_certificate_history`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | no | primary key; Python default `uuid.uuid4` |
| `tenant_id` | `UUID` | no | FK `tenants.id`, indexed |
| `certificate_id` | `UUID` | no | FK `share_certificates.id`, indexed |
| `event_type` | `String(80)` | no | free text; router writes `CERTIFICATE_CREATED`, `STATUS_CHANGED` |
| `from_status` | `String(40)` | yes | |
| `to_status` | `String(40)` | yes | |
| `event_at` | `DateTime(timezone=True)` | yes | set only by the manual history route |
| `related_reference_type` | `String(80)` | yes | free text |
| `related_reference_id` | `String(120)` | yes | free text |
| `notes` | `Text` | yes | |
| `created_at` | `DateTime(timezone=True)` | no | Python default `datetime.utcnow` |
| `updated_at` | `DateTime(timezone=True)` | no | Python default and `onupdate` `datetime.utcnow` |

---

## 5. Keys

Primary keys: `share_certificates.id`, `share_certificate_history.id`.

Foreign keys:

| Table | Column | References | `ondelete` |
|---|---|---|---|
| `share_certificates` | `tenant_id` | `tenants.id` | `CASCADE` |
| `share_certificates` | `entity_id` | `entities.id` | `CASCADE` |
| `share_certificates` | `capital_profile_id` | `share_capital_profiles.id` | `CASCADE` |
| `share_certificates` | `share_class_id` | `share_classes.id` | `RESTRICT` |
| `share_certificates` | `source_transaction_id` | `share_capital_transactions.id` | `SET NULL` |
| `share_certificate_history` | `tenant_id` | `tenants.id` | `CASCADE` |
| `share_certificate_history` | `certificate_id` | `share_certificates.id` | `CASCADE` |

The migration declares the foreign keys with `sa.ForeignKeyConstraint(...)` without explicit names; the
constraint names in a live database were not inspected in this review.

---

## 6. Unique constraints and indexes

| Name | Table | Columns | Kind |
|---|---|---|---|
| `uq_share_certificate_tenant_entity_number` | `share_certificates` | `tenant_id`, `entity_id`, `certificate_number` | unique |
| `ix_share_certificates_tenant_id` | `share_certificates` | `tenant_id` | index |
| `ix_share_certificates_entity_id` | `share_certificates` | `entity_id` | index |
| `ix_share_certificates_capital_profile_id` | `share_certificates` | `capital_profile_id` | index |
| `ix_share_certificates_share_class_id` | `share_certificates` | `share_class_id` | index |
| `ix_share_certificate_history_tenant_id` | `share_certificate_history` | `tenant_id` | index |
| `ix_share_certificate_history_certificate_id` | `share_certificate_history` | `certificate_id` | index |

The index names in the migration match what the models' `index=True` produces under the naming convention
`ix_%(column_0_label)s` in `backend/app/models/base.py`.

---

## 7. Tenant isolation

- `tenant_id` is present, non-null and indexed on both tables.
- The router filters every query on `tenant_id == context.tenant.id` (see [SECURITY.md](SECURITY.md)).
- The database does not itself guarantee that a certificate's `entity_id`, `capital_profile_id`,
  `share_class_id` or `source_transaction_id` belong to the same tenant: the foreign keys are single-column.
  The guarantee comes from `validate_links` in the router at create time.
- Likewise nothing at database level forces `share_certificate_history.tenant_id` to equal the tenant of
  its certificate; the router sets it from the request context.

---

## 8. Status and enumerated values

No database enum or check constraint exists. Values seen in code:

| Column | Values |
|---|---|
| `share_certificates.certificate_type` | `ORIGINAL` (default); `DUPLICATE`, `RENEWED`, `SPLIT`, `CONSOLIDATED` (dashboard constant `CERTIFICATE_TYPES`) |
| `share_certificates.status` | `ISSUED` (default); `PENDING_SIGNATURE`, `CANCELLED`, `SURRENDERED` (dashboard constant `STATUSES`) |
| `share_certificate_history.event_type` | `CERTIFICATE_CREATED`, `STATUS_CHANGED` (router); any string via the manual route |

The router upper-cases these values before storing them; the database accepts any string.

---

## 9. History tables

`share_certificate_history` is the only history structure. It records creation and status changes. It holds
no actor (no user column), no old / new values for fields other than status, and no link to a central audit
log. Rows are inserted, never updated by the router, but nothing in the schema prevents update or delete.

---

## 10. Integrity gaps

1. `source_transaction_id` has a foreign key but no index (PR-055 report: Low `INDEX_COVERAGE`,
   `share_certificates.source_transaction_id -> share_capital_transactions.id`).
2. `status`, `certificate_type` and `event_type` are unconstrained free text.
3. `number_of_shares` has no `> 0` check.
4. `distinctive_from` / `distinctive_to` are text: no ordering, size or overlap constraint is possible.
5. No column links a duplicate or renewed certificate to the certificate it replaces.
6. The holder is not a foreign key to `shareholder_people` (PR-010); `document_reference` is not a foreign
   key to a document table (PR-013).
7. `ON DELETE CASCADE` on `entity_id` and `capital_profile_id` removes certificates, and through
   `certificate_id` their history, when the parent row is deleted.
8. No composite index supports the list query's ordering (`issue_date`, `created_at`) or the status filter
   within a tenant.
9. `cancellation_date` is not tied to a cancelled status by any constraint.
10. Timestamps and `id` have Python-side defaults only; rows inserted outside the ORM must supply them.
11. There is no table for numbering series, signatories, print log or generated-document versions.

---

## 11. Data retention and immutability

- Target: share certificates and their history are permanent compliance records. They must never be
  hard-deleted; a certificate leaves circulation by status change, with the replacing certificate linked.
- As built: the API has no delete route, and identity fields cannot be changed through PATCH. The schema
  itself permits deletion through cascades (gap 7) and does not make history append-only.
- Target: generated certificate documents are stored as immutable versions; a regenerated certificate adds a
  version and never overwrites an earlier one. As built there is nothing to version.

---

## 12. Planned schema (proposals, not implemented)

| Proposal | Purpose |
|---|---|
| `share_certificates.replaces_certificate_id` (self FK) | link duplicate / renewed certificates to the original |
| numeric distinctive range columns, or a child table of ranges per certificate | overlap and size validation |
| `share_certificates.shareholder_id` → `shareholder_people.id` | holder identity |
| check constraints on `status`, `certificate_type`, `number_of_shares > 0` | value integrity |
| index on `source_transaction_id` | PR-055 finding |
| actor column on `share_certificate_history` | attributable history |
| numbering-series, print-log and signatory tables | numbering, printing, signature capture |
| replace `CASCADE` with `RESTRICT` on `entity_id` and `capital_profile_id` | permanent history |

Any of these must be delivered by a new migration; `0028_share_certificates` must not be edited once applied.
