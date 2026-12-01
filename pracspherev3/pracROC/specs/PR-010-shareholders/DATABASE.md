# PR-010-shareholders — DATABASE.md

## 1. Purpose

This document describes the schema owned by PR-010 as it exists in the models
(`backend/app/models/shareholder_*.py`) and in migration `backend/migrations/versions/0010_shareholders.py`,
and lists the integrity work still required. Where model and migration differ, both are stated.

---

## 2. Tables

| Table | Model class | Model file |
|---|---|---|
| `shareholder_people` | `ShareholderPerson` | `backend/app/models/shareholder_person.py` |
| `shareholder_memberships` | `ShareholderMembership` | `backend/app/models/shareholder_membership.py` |
| `shareholder_holdings` | `ShareholderHolding` | `backend/app/models/shareholder_holding.py` |
| `shareholder_joint_holders` | `ShareholderJointHolder` | `backend/app/models/shareholder_joint_holder.py` |
| `shareholder_nominees` | `ShareholderNominee` | `backend/app/models/shareholder_nominee.py` |
| `shareholder_beneficial_owners` | `ShareholderBeneficialOwner` | `backend/app/models/shareholder_beneficial_owner.py` |
| `shareholder_holding_history` | `ShareholderHoldingHistory` | `backend/app/models/shareholder_holding_history.py` |

All seven classes use `TimestampMixin` (`created_at`, `updated_at`, both `DateTime(timezone=True)`, not null,
Python-side default `datetime.utcnow`, `updated_at` also `onupdate`). The migration defines no server default
for the timestamps, so rows inserted outside the ORM must supply them. All primary keys are
`UUID(as_uuid=True)` with Python-side default `uuid.uuid4` and no server default.

`backend/app/models/shareholder.py` is a one-line legacy scaffold and defines no table.

---

## 3. Column definitions

### 3.1 `shareholder_people`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | PK |
| `tenant_id` | UUID | No | FK `tenants.id` `ondelete=CASCADE`; indexed |
| `holder_type` | String(40) | No | server default `INDIVIDUAL`; free text, upper-cased by the router |
| `name` | String(220) | No | indexed |
| `pan` | String(20) | Yes | upper-cased by the router; no format check |
| `email` | String(320) | Yes | lower-cased by the router; no format check |
| `phone` | String(40) | Yes | |
| `address_line1` | String(240) | Yes | |
| `address_line2` | String(240) | Yes | |
| `city` | String(120) | Yes | |
| `state` | String(120) | Yes | |
| `postal_code` | String(20) | Yes | |
| `country` | String(120) | Yes | schema default `India`; no database default |
| `status` | String(40) | No | server default `ACTIVE`; free text |
| `created_at`, `updated_at` | DateTime(tz) | No | from `TimestampMixin` |

### 3.2 `shareholder_memberships`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | PK |
| `tenant_id` | UUID | No | FK `tenants.id` CASCADE; indexed |
| `shareholder_id` | UUID | No | FK `shareholder_people.id` CASCADE; indexed |
| `entity_id` | UUID | No | FK `entities.id` CASCADE; indexed |
| `folio_number` | String(80) | Yes | not unique |
| `member_since` | Date | Yes | |
| `cessation_date` | Date | Yes | |
| `promoter_status` | String(60) | Yes | free text, stored as supplied |
| `membership_status` | String(40) | No | server default `ACTIVE`; upper-cased by the router |
| `created_at`, `updated_at` | DateTime(tz) | No | |

### 3.3 `shareholder_holdings`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | PK |
| `tenant_id` | UUID | No | FK `tenants.id` CASCADE; indexed |
| `shareholder_id` | UUID | No | FK `shareholder_people.id` CASCADE; indexed |
| `membership_id` | UUID | No | FK `shareholder_memberships.id` CASCADE; indexed |
| `share_class` | String(80) | No | server default `EQUITY`; free text, not linked to `share_classes` |
| `shares_held` | String(40) | No | quantity stored as text |
| `percentage_holding` | Numeric(10, 6) | Yes | schema restricts to 0–100 |
| `face_value` | Numeric(12, 4) | Yes | |
| `certificate_numbers` | String(500) | Yes | free text |
| `distinctive_numbers` | String(500) | Yes | free text |
| `status` | String(40) | No | server default `ACTIVE` |
| `created_at`, `updated_at` | DateTime(tz) | No | |

### 3.4 `shareholder_joint_holders`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | PK |
| `tenant_id` | UUID | No | FK `tenants.id` CASCADE; indexed |
| `shareholder_id` | UUID | No | FK `shareholder_people.id` CASCADE; indexed |
| `membership_id` | UUID | Yes | FK `shareholder_memberships.id` CASCADE; indexed |
| `name` | String(220) | No | |
| `pan` | String(20) | Yes | |
| `holder_order` | Integer | No | server default `2`; schema range 2–10 |
| `status` | String(40) | No | server default `ACTIVE` |
| `created_at`, `updated_at` | DateTime(tz) | No | |

### 3.5 `shareholder_nominees`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | PK |
| `tenant_id` | UUID | No | FK `tenants.id` CASCADE; indexed |
| `shareholder_id` | UUID | No | FK `shareholder_people.id` CASCADE; indexed |
| `membership_id` | UUID | Yes | FK `shareholder_memberships.id` CASCADE; index declared in the model only |
| `nominee_name` | String(220) | No | |
| `relationship` | String(100) | Yes | |
| `effective_date` | Date | Yes | |
| `status` | String(40) | No | server default `ACTIVE` |
| `document_reference` | String(240) | Yes | free text; not a foreign key to a document |
| `created_at`, `updated_at` | DateTime(tz) | No | |

### 3.6 `shareholder_beneficial_owners`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | PK |
| `tenant_id` | UUID | No | FK `tenants.id` CASCADE; indexed |
| `shareholder_id` | UUID | No | FK `shareholder_people.id` CASCADE; indexed |
| `membership_id` | UUID | Yes | FK `shareholder_memberships.id` CASCADE; index declared in the model only |
| `beneficial_owner_name` | String(220) | No | |
| `pan` | String(20) | Yes | |
| `ownership_percent` | Numeric(10, 6) | Yes | schema restricts to 0–100 |
| `declaration_status` | String(60) | Yes | free text |
| `sbo_status` | String(60) | Yes | free text |
| `document_reference` | String(240) | Yes | free text |
| `created_at`, `updated_at` | DateTime(tz) | No | |

This table has no `status` column.

### 3.7 `shareholder_holding_history`

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | UUID | No | PK |
| `tenant_id` | UUID | No | FK `tenants.id` CASCADE; indexed |
| `shareholder_id` | UUID | No | FK `shareholder_people.id` CASCADE; indexed |
| `membership_id` | UUID | Yes | FK `shareholder_memberships.id` CASCADE; index declared in the model only |
| `event_date` | Date | Yes | |
| `event_type` | String(60) | No | free text, upper-cased by the router |
| `share_class` | String(80) | Yes | upper-cased by the router |
| `shares_before` | String(40) | Yes | text |
| `shares_change` | String(40) | Yes | text |
| `shares_after` | String(40) | Yes | text |
| `percentage_after` | Numeric(10, 6) | Yes | schema restricts to 0–100 |
| `reference` | String(240) | Yes | free text (for example a resolution or SRN reference) |
| `created_at`, `updated_at` | DateTime(tz) | No | |

---

## 4. Keys and relationships

```text
tenants ──< shareholder_people ──< shareholder_memberships >── entities
                    │                       │
                    ├──< shareholder_holdings >──┘ (membership_id NOT NULL)
                    ├──< shareholder_joint_holders      (membership_id NULL allowed)
                    ├──< shareholder_nominees           (membership_id NULL allowed)
                    ├──< shareholder_beneficial_owners  (membership_id NULL allowed)
                    └──< shareholder_holding_history    (membership_id NULL allowed)
```

Every foreign key is declared with `ondelete="CASCADE"`. The migration declares the foreign keys with
`sa.ForeignKeyConstraint` and no explicit name; the effective constraint names depend on how the Alembic
environment applies the naming convention from `backend/app/models/base.py`
(`fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`) and were not inspected on a live database.

No SQLAlchemy `relationship()` is defined on any of the seven models; joins are written by hand.

---

## 5. Unique constraints and indexes

There is no unique constraint and no check constraint on any of the seven tables.

Indexes created by the migration (17):

| Table | Index |
|---|---|
| `shareholder_people` | `ix_shareholder_people_tenant_id`, `ix_shareholder_people_name` |
| `shareholder_memberships` | `ix_shareholder_memberships_tenant_id`, `ix_shareholder_memberships_shareholder_id`, `ix_shareholder_memberships_entity_id` |
| `shareholder_holdings` | `ix_shareholder_holdings_tenant_id`, `ix_shareholder_holdings_shareholder_id`, `ix_shareholder_holdings_membership_id` |
| `shareholder_joint_holders` | `ix_shareholder_joint_holders_tenant_id`, `ix_shareholder_joint_holders_shareholder_id`, `ix_shareholder_joint_holders_membership_id` |
| `shareholder_nominees` | `ix_shareholder_nominees_tenant_id`, `ix_shareholder_nominees_shareholder_id` |
| `shareholder_beneficial_owners` | `ix_shareholder_beneficial_owners_tenant_id`, `ix_shareholder_beneficial_owners_shareholder_id` |
| `shareholder_holding_history` | `ix_shareholder_holding_history_tenant_id`, `ix_shareholder_holding_history_shareholder_id` |

Model / migration drift: the models declare `index=True` on `membership_id` for `shareholder_nominees`,
`shareholder_beneficial_owners` and `shareholder_holding_history`, but the migration does not create
`ix_shareholder_nominees_membership_id`, `ix_shareholder_beneficial_owners_membership_id` or
`ix_shareholder_holding_history_membership_id`. `docs/audits/pr055-database-integrity.md` records these as
three `LOW - INDEX_COVERAGE` findings against `0010_shareholders.py`.

---

## 6. Tenant isolation

- `tenant_id` is present, not null and indexed on all seven tables.
- The database does not tie a child row's tenant to its parent's tenant: foreign keys are single-column, so a
  holding could in principle reference a membership of another tenant. Isolation is enforced in the router
  (`get_shareholder_or_404`, `validate_entity`, `validate_membership`), not by composite keys.
- Deleting a tenant, a holder, a membership or an entity cascades to the dependent rows.

---

## 7. Status and enumerated values

No database enum type is used. `holder_type`, `status`, `membership_status`, `promoter_status`,
`share_class`, `declaration_status`, `sbo_status` and `event_type` are unconstrained strings. The defaults
are `INDIVIDUAL`, `ACTIVE`, `ACTIVE`, none, `EQUITY`, none, none and none respectively. The target
vocabularies are listed in [SPEC.md](SPEC.md) section 5.4 and are `Planned`.

---

## 8. History tables

`shareholder_holding_history` is a domain ledger of holding changes, entered explicitly through
`POST /shareholders/{id}/holding-history`. It is not an audit table: it records no actor and no field-level
before / after of master data. There is no `*_history` table for changes to the holder, membership, nominee
or beneficial-owner records.

---

## 9. Integrity gaps

| # | Gap | Target (Planned) |
|---|---|---|
| 1 | Share quantities are `String(40)` | `Numeric` / `BigInteger` columns with a data migration and non-negative checks |
| 2 | No unique constraint on folio | `uq_shareholder_memberships_tenant_entity_folio` on (`tenant_id`, `entity_id`, `folio_number`) — proposed name |
| 3 | No uniqueness on (membership, share class) holdings | unique or explicitly lot-based design |
| 4 | Missing `membership_id` indexes on three tables | follow-up migration creating the three indexes named in section 5 |
| 5 | No check constraints on percentages, dates or `holder_order` | `CHECK` constraints mirroring the schema ranges |
| 6 | Free-text status columns | constrained vocabularies (check constraint or lookup) |
| 7 | `share_class` not linked to `share_classes` (PR-027) | foreign key or validated code |
| 8 | No `created_by` / `updated_by` columns | actor columns or central audit event |
| 9 | `document_reference` is free text | reference to a document record (PR-013) |
| 10 | Cascade delete from `entities` and `shareholder_people` removes history | restrict deletion or soft-delete for statutory records |
| 11 | No composite tenant-scoped foreign keys | composite keys or database row-level security |
| 12 | Address fields exist only on the holder master | per-membership registered address where the register requires it |

---

## 10. Retention and immutability

Member records and the history of holdings are statutory records that a company must preserve; the
retention period and the form of the register must come from versioned compliance rules and be verified
against current law before being relied on. As built:

- No row is ever soft-deleted; there is no `deleted_at` or archival flag.
- No API route deletes a row, but `ON DELETE CASCADE` from `tenants`, `entities`, `shareholder_people` and
  `shareholder_memberships` physically removes dependent rows, including history.
- History rows can be changed by any code with database access; there is no trigger or permission that
  makes them append-only.
