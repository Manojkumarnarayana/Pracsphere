# PR-026-statutory-registers — DATABASE.md

## 1. Purpose

This document describes the database schema of **PR-026 — Statutory Registers** as it exists in the working tree, taken from the three model files and migration `0026_statutory_registers`, and lists the schema work the target state still needs. Static review of 2026-10-03; no migration was applied and no database was inspected.

---

## 2. Tables

| Table | Model | File | Rows represent |
|---|---|---|---|
| `statutory_registers` | `StatutoryRegister` | `backend/app/models/statutory_register.py` | One register kept by one entity (for example the entity's MGT-1) |
| `statutory_register_entries` | `StatutoryRegisterEntry` | `backend/app/models/statutory_register_entry.py` | One line in a register |
| `statutory_register_history` | `StatutoryRegisterHistory` | `backend/app/models/statutory_register_history.py` | One event on a register or on one of its entries |

All three use `TimestampMixin` from `backend/app/models/base.py` (`created_at`, `updated_at`) and are imported in `backend/app/models/__init__.py`.

All rows are tenant scoped: every table has a non-null, indexed `tenant_id`.

---

## 3. `statutory_registers`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4`; no server default |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete=CASCADE`, indexed |
| `entity_id` | `UUID` | No | FK `entities.id`, `ondelete=CASCADE`, indexed |
| `financial_year_id` | `UUID` | Yes | FK `entity_financial_years.id`, `ondelete=SET NULL`, indexed |
| `register_code` | `String(80)` | No | Indexed. Upper-cased by the router (for example `MGT-1`) |
| `register_type` | `String(100)` | No | Free text, upper-cased by the router (for example `MEMBERS`) |
| `register_name` | `String(240)` | No | Display name |
| `statutory_reference` | `String(240)` | Yes | Free text (for example a section or rule citation) |
| `status` | `String(40)` | No | Model default and server default `ACTIVE` |
| `notes` | `Text` | Yes | |
| `created_at` | `DateTime(timezone=True)` | No | Python default `datetime.utcnow`; no server default |
| `updated_at` | `DateTime(timezone=True)` | No | Python default and `onupdate` `datetime.utcnow`; no server default |

Constraints and indexes:

| Name | Kind | Columns |
|---|---|---|
| `uq_statutory_register_tenant_entity_code` | Unique | `tenant_id`, `entity_id`, `register_code` |
| `ix_statutory_registers_tenant_id` | Index | `tenant_id` |
| `ix_statutory_registers_entity_id` | Index | `entity_id` |
| `ix_statutory_registers_financial_year_id` | Index | `financial_year_id` |
| `ix_statutory_registers_register_code` | Index | `register_code` |

The unique constraint does not include `financial_year_id`. An entity can therefore hold exactly one register per code; a register kept per financial year (the MBP-1 mock is filtered by FY) needs either the year inside the code or a changed constraint.

---

## 4. `statutory_register_entries`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete=CASCADE`, indexed |
| `register_id` | `UUID` | No | FK `statutory_registers.id`, `ondelete=CASCADE`, indexed |
| `entry_number` | `String(100)` | Yes | Folio / serial / charge ID as text. Not unique |
| `effective_date` | `Date` | Yes | Date the entry takes effect |
| `party_name` | `String(240)` | Yes | Member, director, lender or other party |
| `party_reference_type` | `String(80)` | Yes | Free text label for the kind of party record |
| `party_reference_id` | `String(120)` | Yes | Identifier of the party record as a string. No foreign key |
| `entry_type` | `String(100)` | No | Free text, upper-cased by the router (for example `MEMBER`) |
| `payload_json` | `Text` | Yes | Register-specific fields. The router requires a JSON object; the column itself is plain text |
| `source_reference_type` | `String(80)` | Yes | Free text label for what caused the entry. `NULL` is reported as `MANUAL` by the summary endpoint |
| `source_reference_id` | `String(120)` | Yes | Identifier of the source record as a string. No foreign key |
| `sort_order` | `Integer` | No | Model default `0`, server default `0` |
| `status` | `String(40)` | No | Model default and server default `ACTIVE` |
| `notes` | `Text` | Yes | |
| `created_at` | `DateTime(timezone=True)` | No | Python default `datetime.utcnow` |
| `updated_at` | `DateTime(timezone=True)` | No | Python default and `onupdate` `datetime.utcnow` |

Indexes: `ix_statutory_register_entries_tenant_id` (`tenant_id`), `ix_statutory_register_entries_register_id` (`register_id`). No unique constraint.

---

## 5. `statutory_register_history`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete=CASCADE`, indexed |
| `register_id` | `UUID` | No | FK `statutory_registers.id`, `ondelete=CASCADE`, indexed |
| `event_type` | `String(80)` | No | See section 7 |
| `from_status` | `String(40)` | Yes | |
| `to_status` | `String(40)` | Yes | |
| `event_at` | `DateTime(timezone=True)` | Yes | Set only by manual history entries; automatic rows leave it `NULL` and rely on `created_at` |
| `related_reference_type` | `String(80)` | Yes | `REGISTER_ENTRY` for entry events written by the router |
| `related_reference_id` | `String(120)` | Yes | Entry `id` as a string for entry events. No foreign key |
| `notes` | `Text` | Yes | For `ENTRY_UPDATED`, a JSON document `{"previous": {...}}` holding the replaced values |
| `created_at` | `DateTime(timezone=True)` | No | Python default `datetime.utcnow` |
| `updated_at` | `DateTime(timezone=True)` | No | Python default and `onupdate` `datetime.utcnow` |

Indexes: `ix_statutory_register_history_tenant_id` (`tenant_id`), `ix_statutory_register_history_register_id` (`register_id`).

There is no separate entry-history table. Entry events are rows of this table that carry `related_reference_type = 'REGISTER_ENTRY'` and the entry id in `related_reference_id`.

---

## 6. Keys

| Table | Column | References | `ondelete` |
|---|---|---|---|
| `statutory_registers` | `tenant_id` | `tenants.id` | `CASCADE` |
| `statutory_registers` | `entity_id` | `entities.id` | `CASCADE` |
| `statutory_registers` | `financial_year_id` | `entity_financial_years.id` | `SET NULL` |
| `statutory_register_entries` | `tenant_id` | `tenants.id` | `CASCADE` |
| `statutory_register_entries` | `register_id` | `statutory_registers.id` | `CASCADE` |
| `statutory_register_history` | `tenant_id` | `tenants.id` | `CASCADE` |
| `statutory_register_history` | `register_id` | `statutory_registers.id` | `CASCADE` |

The migration declares primary and foreign keys without explicit names. `backend/migrations/env.py` sets `target_metadata = Base.metadata`, whose naming convention in `models/base.py` is `pk_%(table_name)s` and `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`. The names actually present in a database were not checked in this review.

---

## 7. Status and enum values

No column is an enum or carries a check constraint. The values below are the ones that appear in the source; every one of these columns accepts any string of the permitted length.

| Column | Values seen in code | Where |
|---|---|---|
| `statutory_registers.status` | `ACTIVE` (default) | Model, migration, schema |
| `statutory_registers.status` | Anything matching `/REVIEW\|REBUILD/i` | Read by `RegistersDashboardPage.tsx` to show "Review Required"; never set by the backend or the UI |
| `statutory_register_entries.status` | `ACTIVE` (default) | Model, migration, schema |
| `statutory_register_entries.status` | `ACTIVE`, `PENDING_UPDATE`, `CEASED` (MGT-1); `PENDING`, `RECEIVED`, `EXPIRED` (MBP-1); `OPEN`, `MODIFIED`, `SATISFIED`, `CLOSED` (CHG-7) | Offered by the frontend register configurations in `frontend/src/pages/registers/*RegisterPage.tsx`; `PENDING_UPDATE` and `CEASED` also in test data |
| `statutory_register_history.event_type` | `REGISTER_CREATED`, `STATUS_CHANGED`, `ENTRY_ADDED`, `ENTRY_UPDATED` | Written by the router |
| `statutory_register_history.related_reference_type` | `REGISTER_ENTRY` | Constant `ENTRY_REFERENCE_TYPE` in the router |
| `statutory_registers.register_code` / `register_type` | `MGT-1` / `MEMBERS`, `MBP-1` / `DIRECTOR_INTERESTS`, `CHG-7` / `CHARGES` | Frontend register configurations (sent by `createRegister`) and test data; there is no catalogue table |
| `statutory_register_entries.entry_type` | `MEMBER`, `DISCLOSURE`, `CHARGE` | Frontend register configurations and test data |

The summary endpoint reports two synthetic keys that are not stored: `MANUAL` for entries whose `source_reference_type` is `NULL`, and `UNKNOWN` for a `NULL` entry status (which the `NOT NULL` column cannot hold).

---

## 8. Tenant isolation

- `tenant_id` is present, `NOT NULL`, indexed and a foreign key to `tenants.id` on all three tables.
- Entries and history rows repeat `tenant_id` instead of inheriting it through `register_id`, so every query can filter on it directly. Nothing in the schema forces an entry's `tenant_id` to equal its register's `tenant_id` (no composite foreign key); the router guarantees it by loading the register with the caller's tenant before inserting.
- `entity_id` and `financial_year_id` are plain foreign keys. The database does not prove that the entity or financial year belongs to the same tenant; the router checks this on create only (see [SECURITY.md](SECURITY.md)).

---

## 9. Integrity gaps

1. **No register catalogue.** `register_code`, `register_type` and `entry_type` are free text. There is no table of register definitions (code, statutory reference, applicable entity types, field layout, version).
2. **`payload_json` is `Text`,** not `JSONB`. Its fields cannot be indexed, queried or constrained, and nothing ties them to a versioned layout.
3. **String references without foreign keys:** `party_reference_id`, `source_reference_id`, `related_reference_id`. A reference can point at nothing, or at a row of another tenant.
4. **No actor columns.** No table records who created or changed a row.
5. **No uniqueness inside a register.** Two entries can share `entry_number`; nothing prevents duplicate folios or charge IDs.
6. **No status constraint or index.** `status` is unconstrained on both tables and is not indexed although both list endpoints filter on it. Entry ordering columns `sort_order` and `effective_date` are not indexed.
7. **No index for entry history lookups.** `list_register_entry_history` filters `statutory_register_history` on `related_reference_type` and `related_reference_id`; only `register_id` and `tenant_id` are indexed.
8. **Cascading deletes on statutory records.** Deleting an entity or a tenant removes its registers, entries and history (`CASCADE`). Deleting a register removes its entries and history. This conflicts with the platform requirement of a permanent compliance history.
9. **History is mutable at the database level.** No trigger or permission prevents update or delete of `statutory_register_history` rows. The API exposes no update or delete for them.
10. **Timestamps have no server default** and use naive `datetime.utcnow` against timezone-aware columns. Rows inserted outside the ORM must supply `id`, `created_at` and `updated_at`.
11. **One register per code per entity** (section 3) blocks per-financial-year registers.

---

## 10. Data retention and immutability

- Statutory registers are long-lived records; several must be preserved permanently or for a prescribed number of years under the Companies Act, 2013 and its rules. The retention period for each register must be held in versioned compliance rules and re-verified against current MCA notifications, not hard-coded.
- As built, nothing is immutable: entries are updated in place. Since the router change reviewed here, each update writes the replaced values into `statutory_register_history.notes`, so the previous state of the changed fields is recoverable from history. The entry row itself keeps no version number.
- There is no delete endpoint, but database cascades (gap 8) can remove registers.

---

## 11. Target schema (Planned)

| Item | Purpose |
|---|---|
| `statutory_register_definitions` (code, name, statutory reference, entity-type applicability, field layout, version, effective dates) | Versioned register formats instead of free text; platform rules 1 and 9 |
| `definition_id` / `definition_version` on `statutory_registers` | Pin each register to the format it was kept under |
| `payload_json` as `JSONB`, validated against the definition | Queryable, constrained entry data |
| `created_by_user_id`, `updated_by_user_id` on registers and entries; `actor_user_id` on history | Audit actor |
| Typed nullable foreign keys or a validated reference resolver for party and source references | Provenance that cannot dangle or cross tenants |
| Entry versioning (`version`, `supersedes_entry_id`, `struck_off_at`, `strike_reason`) | Corrections that keep the original visible |
| Review columns (`review_status`, `reviewed_by_user_id`, `reviewed_at`) | Maker-checker on entries |
| Check constraints or lookup tables for `status` and `event_type` | Closed vocabularies |
| Indexes on `(tenant_id, register_id, sort_order, effective_date)`, `(tenant_id, status)` and `(register_id, related_reference_type, related_reference_id)` | Match the list queries |
| `RESTRICT` instead of `CASCADE` from `entities` and for `register_id` | Protect permanent records |

All of these require new migrations; see [MIGRATION.md](MIGRATION.md).
