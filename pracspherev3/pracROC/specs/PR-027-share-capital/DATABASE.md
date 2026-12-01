# PR-027-share-capital — DATABASE.md

## 1. Purpose

This document describes the database schema of the share-capital module as defined by the SQLAlchemy models in `backend/app/models/` and the Alembic revisions `backend/migrations/versions/0027_share_capital.py` and `0052_directors_txn_transfer.py`. It records integrity gaps against the target specification. The schema was read, not inspected on a live database.

---

## 2. Tables

| Table | Model | Created by | Purpose |
| --- | --- | --- | --- |
| `share_capital_profiles` | `ShareCapitalProfile` | `0027_share_capital` | Capital position of one entity |
| `share_classes` | `ShareClass` | `0027_share_capital` | Classes of shares under a profile |
| `share_capital_transactions` | `ShareCapitalTransaction` | `0027_share_capital`; seven columns added by `0052_directors_txn_transfer` | Corporate actions and transfers |
| `share_capital_history` | `ShareCapitalHistory` | `0027_share_capital` | Events about a profile and its transactions |

All rows are tenant scoped. All four models use `TimestampMixin` from `backend/app/models/base.py`, which adds `created_at` and `updated_at` (timezone-aware, non-null, set by the ORM; the migration defines no server default for them or for `id`).

---

## 3. `share_capital_profiles`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key; ORM default `uuid.uuid4` |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `entity_id` | UUID | No | FK `entities.id` `ON DELETE CASCADE`; indexed |
| `financial_year_id` | UUID | Yes | FK `entity_financial_years.id` `ON DELETE SET NULL`; indexed |
| `authorised_capital` | NUMERIC(18, 2) | Yes | |
| `issued_capital` | NUMERIC(18, 2) | Yes | |
| `subscribed_capital` | NUMERIC(18, 2) | Yes | |
| `paid_up_capital` | NUMERIC(18, 2) | Yes | |
| `currency` | VARCHAR(10) | No | Server default `INR` |
| `status` | VARCHAR(40) | No | Server default `ACTIVE`; free text |
| `notes` | TEXT | Yes | |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | ORM defaults |

Unique constraint: `uq_share_capital_profile_tenant_entity` on `(tenant_id, entity_id)`.

Indexes: `ix_share_capital_profiles_tenant_id`, `ix_share_capital_profiles_entity_id`, `ix_share_capital_profiles_financial_year_id`.

---

## 4. `share_classes`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `capital_profile_id` | UUID | No | FK `share_capital_profiles.id` `ON DELETE CASCADE`; indexed |
| `class_code` | VARCHAR(80) | No | Stored upper-case by the router |
| `class_name` | VARCHAR(180) | No | |
| `security_type` | VARCHAR(80) | No | Free text, stored upper-case |
| `face_value` | NUMERIC(14, 4) | No | |
| `authorised_shares` | NUMERIC(20, 4) | Yes | |
| `issued_shares` | NUMERIC(20, 4) | Yes | |
| `subscribed_shares` | NUMERIC(20, 4) | Yes | |
| `paid_up_shares` | NUMERIC(20, 4) | Yes | |
| `share_premium` | NUMERIC(18, 2) | Yes | |
| `voting_rights` | VARCHAR(180) | Yes | Free text |
| `dividend_rights` | VARCHAR(180) | Yes | Free text |
| `status` | VARCHAR(40) | No | Server default `ACTIVE` |
| `notes` | TEXT | Yes | |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | ORM defaults |

Indexes: `ix_share_classes_tenant_id`, `ix_share_classes_capital_profile_id`. No unique constraint.

Referenced by `share_certificates.share_class_id` with `ON DELETE RESTRICT` (`0028_share_certificates`).

---

## 5. `share_capital_transactions`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `capital_profile_id` | UUID | No | FK `share_capital_profiles.id` `ON DELETE CASCADE`; indexed |
| `share_class_id` | UUID | Yes | FK `share_classes.id` `ON DELETE SET NULL`; indexed |
| `transaction_type` | VARCHAR(80) | No | Free text, stored upper-case |
| `transaction_date` | DATE | No | |
| `share_count` | NUMERIC(20, 4) | Yes | |
| `face_value` | NUMERIC(14, 4) | Yes | |
| `amount` | NUMERIC(18, 2) | Yes | |
| `premium_amount` | NUMERIC(18, 2) | Yes | |
| `resolution_id` | UUID | Yes | FK `resolutions.id` `ON DELETE SET NULL`; not indexed |
| `event_filing_workspace_id` | UUID | Yes | FK `event_filing_workspaces.id` `ON DELETE SET NULL`; not indexed |
| `reference_number` | VARCHAR(120) | Yes | |
| `status` | VARCHAR(40) | No | Server default `DRAFT`; free text |
| `notes` | TEXT | Yes | |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | ORM defaults |
| `from_shareholder_id` | UUID | Yes | Added by `0052_directors_txn_transfer`; FK `shareholder_people.id` `ON DELETE SET NULL`; indexed |
| `to_shareholder_id` | UUID | Yes | Added by `0052_directors_txn_transfer`; FK `shareholder_people.id` `ON DELETE SET NULL`; indexed |
| `folio_number` | VARCHAR(100) | Yes | Added by `0052_directors_txn_transfer` |
| `certificate_number` | VARCHAR(100) | Yes | Added by `0052_directors_txn_transfer` |
| `distinctive_numbers` | VARCHAR(500) | Yes | Added by `0052_directors_txn_transfer`; free text |
| `instrument_status` | VARCHAR(40) | Yes | Added by `0052_directors_txn_transfer`; stored upper-case |
| `stamp_duty` | NUMERIC(18, 2) | Yes | Added by `0052_directors_txn_transfer` |

Indexes: `ix_share_capital_transactions_tenant_id`, `ix_share_capital_transactions_capital_profile_id`, `ix_share_capital_transactions_share_class_id`, `ix_share_capital_transactions_from_shareholder_id`, `ix_share_capital_transactions_to_shareholder_id`.

Explicitly named foreign keys (the conventional name would exceed 63 characters): `fk_sc_txn_from_shareholder_id_shareholder_people`, `fk_sc_txn_to_shareholder_id_shareholder_people`.

Referenced by `share_certificates.source_transaction_id` with `ON DELETE SET NULL` (`0028_share_certificates`).

---

## 6. `share_capital_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | No | Primary key |
| `tenant_id` | UUID | No | FK `tenants.id` `ON DELETE CASCADE`; indexed |
| `capital_profile_id` | UUID | No | FK `share_capital_profiles.id` `ON DELETE CASCADE`; indexed |
| `event_type` | VARCHAR(80) | No | See section 8 |
| `from_status` | VARCHAR(40) | Yes | |
| `to_status` | VARCHAR(40) | Yes | |
| `event_at` | TIMESTAMPTZ | Yes | Set only by the manual history route; router-written events leave it null |
| `related_reference_type` | VARCHAR(80) | Yes | `SHARE_CAPITAL_TRANSACTION` for transaction events |
| `related_reference_id` | VARCHAR(120) | Yes | Transaction id as text; not a foreign key |
| `notes` | TEXT | Yes | |
| `created_at`, `updated_at` | TIMESTAMPTZ | No | ORM defaults |

Indexes created by the migration: `ix_share_capital_history_tenant_id`, `ix_share_capital_history_profile_id`.

---

## 7. Keys and Constraint Names

- Primary keys: `id` on each table.
- The foreign keys and primary keys in `0027_share_capital` are declared without explicit names. `backend/migrations/env.py` passes `Base.metadata`, whose naming convention is defined in `backend/app/models/base.py` (`fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`, `pk_%(table_name)s`). The names actually present in a database were not inspected.
- Tenant consistency between a child row and its profile is enforced by the router only. There is no composite foreign key such as `(tenant_id, capital_profile_id)`.

---

## 8. Status and Enum Values

No column is an enum type and no check constraint exists.

| Column | Values written by the code |
| --- | --- |
| `share_capital_profiles.status` | Default `ACTIVE`; otherwise whatever the caller sends, upper-cased |
| `share_classes.status` | Default `ACTIVE`; otherwise caller value, upper-cased |
| `share_capital_transactions.status` | Default `DRAFT`; otherwise caller value, upper-cased |
| `share_capital_transactions.transaction_type` | Caller value, upper-cased |
| `share_capital_history.event_type` | `CAPITAL_PROFILE_CREATED`, `STATUS_CHANGED`, `TRANSACTION_RECORDED`, `TRANSACTION_STATUS_CHANGED`, plus any value posted to the manual history route |

---

## 9. Tenant Isolation

`tenant_id` is present, non-null and indexed on all four tables, with a cascading foreign key to `tenants`. Every query in the router filters on it. The tenant-wide listings join the profile and filter `tenant_id` on both sides of the join.

---

## 10. Integrity Gaps

1. No unique constraint on `(capital_profile_id, class_code)`; duplicate class codes can be stored.
2. No check constraint on any status or type column.
3. No check for non-negative amounts or for the ordering paid-up ≤ subscribed ≤ issued ≤ authorised.
4. The profile is unique per `(tenant_id, entity_id)` but also has `financial_year_id`; year-wise capital snapshots cannot be stored.
5. Index name drift: the model declares `capital_profile_id` with `index=True`, which under the naming convention is `ix_share_capital_history_capital_profile_id`; the migration creates `ix_share_capital_history_profile_id`. An autogenerate comparison would be expected to report this.
6. `resolution_id` and `event_filing_workspace_id` have no index.
7. `share_capital_history` has no actor column and `related_reference_id` is an unconstrained string.
8. `share_capital_history` inherits `updated_at` with `onupdate`; nothing at the database level prevents an update or delete of a history row.
9. `ON DELETE CASCADE` from `tenants`, `entities` and the profile removes classes, transactions and history. No delete route exists in this module, but the schema does not protect the compliance history.
10. `company_capital_profiles` (created by `0007_company_master`) stores the same four capital amounts for an entity; the two tables are not linked.
11. No source or provenance column exists for data imported from MCA master data or extracted by AI.
12. `distinctive_numbers` is free text on the transaction; the structured ledger belongs to PR-028.

---

## 11. Retention and Immutability

Target: capital transactions and history are permanent compliance records. A completed transaction is never updated or deleted; corrections are new transactions. History is append-only.

As built: no delete route exists; profiles, classes and transactions are updated in place; history rows are only ever inserted by the router. Database-level protection (restrictive foreign keys, revoke of update and delete on the history table, or triggers) is Planned.
