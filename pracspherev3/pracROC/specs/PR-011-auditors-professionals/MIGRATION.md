# PR-011-auditors-professionals — MIGRATION.md

## 1. Purpose

This document describes the database migration that belongs to PR-011: what it creates, how it is reversed,
how to run it, and the follow-up migrations the target design needs. The migration file was read, not executed,
in this review (2026-10-03).

---

## 2. Revision

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0011_auditors_professionals.py` |
| Revision ID | `0011_auditors_professionals` |
| `down_revision` | `0010_shareholders` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Docstring | "PR-011 auditors and professionals", create date 2026-10-01 |
| Previous revision | `0010_shareholders` (its `down_revision` is `0009_directors_kmp`) |
| Next revision | `0012_financial_year` (its `down_revision` is `0011_auditors_professionals`) |

The chain is linear at this revision; there is no branch. The dependency on PR-010 is ordering only: nothing in
this migration references a shareholder table.

---

## 3. Tables created

`upgrade()` creates three tables in dependency order and alters no existing table.

| Order | Table | Depends on | Columns |
|---|---|---|---|
| 1 | `professionals` | `tenants` | 17 |
| 2 | `professional_entity_appointments` | `tenants`, `professionals`, `entities` | 16 |
| 3 | `professional_certifications` | `tenants`, `professionals` | 9 |

`tenants` is created by `backend/migrations/versions/0003_multitenancy.py` (PR-003) and `entities` by
`0006_entity_master.py` (PR-006). Both precede this revision in the linear chain. Column-level detail is in
[DATABASE.md](DATABASE.md).

---

## 4. Constraints and indexes created

### 4.1 Primary keys

Each table declares `id` as `postgresql.UUID(as_uuid=True), primary_key=True, nullable=False`. There is no
server-side default: the value is generated in Python by the model (`default=uuid.uuid4`).

### 4.2 Foreign keys

All foreign keys are declared with `sa.ForeignKeyConstraint` and `ondelete="CASCADE"`. None is given an explicit
name in the migration file.

| Table | Column | References | `ondelete` |
|---|---|---|---|
| `professionals` | `tenant_id` | `tenants.id` | `CASCADE` |
| `professional_entity_appointments` | `tenant_id` | `tenants.id` | `CASCADE` |
| `professional_entity_appointments` | `professional_id` | `professionals.id` | `CASCADE` |
| `professional_entity_appointments` | `entity_id` | `entities.id` | `CASCADE` |
| `professional_certifications` | `tenant_id` | `tenants.id` | `CASCADE` |
| `professional_certifications` | `professional_id` | `professionals.id` | `CASCADE` |

`backend/migrations/env.py` passes `Base.metadata` as `target_metadata`, and that metadata carries the naming
convention defined in `backend/app/models/base.py` (`fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`,
`pk_%(table_name)s`). The constraint names actually produced in a database were not inspected in this review;
read them from the database before writing a follow-up migration that drops or alters one.

### 4.3 Indexes

Seven non-unique single-column indexes are created with explicit names.

| Index | Table | Column |
|---|---|---|
| `ix_professionals_tenant_id` | `professionals` | `tenant_id` |
| `ix_professionals_name` | `professionals` | `name` |
| `ix_professional_entity_appointments_tenant_id` | `professional_entity_appointments` | `tenant_id` |
| `ix_professional_entity_appointments_professional_id` | `professional_entity_appointments` | `professional_id` |
| `ix_professional_entity_appointments_entity_id` | `professional_entity_appointments` | `entity_id` |
| `ix_professional_certifications_tenant_id` | `professional_certifications` | `tenant_id` |
| `ix_professional_certifications_professional_id` | `professional_certifications` | `professional_id` |

### 4.4 Server defaults

| Table | Column | Server default |
|---|---|---|
| `professionals` | `status` | `ACTIVE` |
| `professional_entity_appointments` | `status` | `ACTIVE` |
| `professional_certifications` | `status` | `ACTIVE` |
| `professional_certifications` | `can_certify` | `sa.true()` |

`created_at` and `updated_at` are `NOT NULL` with no server default; the application supplies them through
`TimestampMixin`. A row inserted by raw SQL must set both, and must set `id`.

### 4.5 Not created

The migration creates no unique constraint, no check constraint, no composite index, no enum type and no
history table. The PR-055 audit inventory records an empty `unique_constraints` list for all three models and an empty
`risk_patterns` list for this migration file (`docs/audits/pr055-database-integrity.json`).

---

## 5. Model and migration differences

| Item | Model | Migration |
|---|---|---|
| `status` default | Python-side `default="ACTIVE"` | `server_default="ACTIVE"` |
| `can_certify` default | Python-side `default=True` | `server_default=sa.true()` |
| Index names | generated from `index=True` through the convention `ix_%(column_0_label)s` | written explicitly; the names match the convention |

The models declare no `server_default`, so the server defaults exist only in the migration. `env.py` sets
`compare_type=True` and does not set `compare_server_default`, so an autogenerate run would not report this
difference.

---

## 6. Downgrade behaviour

`downgrade()` drops the three tables in reverse dependency order:

```python
def downgrade():
    op.drop_table("professional_certifications")
    op.drop_table("professional_entity_appointments")
    op.drop_table("professionals")
```

It does not drop the indexes explicitly; dropping a table removes its indexes and constraints. The downgrade is
destructive: every professional, appointment and certification row of every tenant is deleted and cannot be
recovered from the migration. Because `0012_financial_year` revises this revision, a database at a later
revision has to be downgraded through every later migration first.

---

## 7. Commands

Run from the repository root. These commands were not executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0011_auditors_professionals
cd backend && python -m alembic downgrade -1
cd backend && python -m alembic history -r 0010_shareholders:0012_financial_year
```

`scripts/runbackend.py` runs `alembic upgrade head` before the tests and the server.

---

## 8. Data backfill

None. The three tables are new and start empty; the migration inserts no rows and no reference data. No
existing table is changed, so no existing row needs a value.

There is no seed for professional types, appointment types or certification codes because those vocabularies
are not tables (see [DATABASE.md](DATABASE.md) section 8).

---

## 9. Rollback and safety notes

- Take a database backup before downgrading past this revision in any environment that holds real data
  ([docs/runbooks/BACKUP_RESTORE.md](../../docs/runbooks/BACKUP_RESTORE.md)).
- The upgrade is additive. It changes no existing table; adding the foreign keys references `tenants` and
  `entities` but writes nothing to them.
- `ON DELETE CASCADE` on `entity_id` and `professional_id` means that deleting an entity or a professional
  removes its appointment rows. No route in this batch deletes either, but a later batch or a manual
  statement would erase engagement history. See [DATABASE.md](DATABASE.md) section 9.
- Do not edit this revision after it has been applied anywhere. Every change listed below must be a new
  revision.

---

## 10. Follow-up migrations required by the target design

All items are `Planned`; none exists in `backend/migrations/versions/`.

| Change | Reason | Requirement |
|---|---|---|
| Firm table and a nullable firm reference on `professionals` and on appointments | a firm must be a record of its own | REQ-PRO-DB-007 |
| Unique constraints on membership number and FRN per tenant and institute | prevent duplicate masters | REQ-PRO-DB-008 |
| Check constraint `term_end >= term_start` | protect the engagement period | REQ-PRO-DB-009 |
| Replace `CASCADE` with `RESTRICT` (or soft delete) on `entity_id` and `professional_id` | keep compliance history | REQ-PRO-DB-010 |
| `created_by` / `updated_by` columns and an appointment history table | audit and history | REQ-PRO-AUD-002, REQ-PRO-AUD-003 |
| Composite foreign keys, or an equivalent, tying an appointment's tenant to its professional and entity | tenant consistency in the database | REQ-PRO-TEN-004 |
| Composite index on (`tenant_id`, `entity_id`, `status`) for "current auditor of an entity" | planned entity-side lookup | REQ-PRO-API-006 |

Each follow-up that adds a `NOT NULL` column, a unique constraint or a check constraint needs a data check
first: existing rows may hold duplicate identifiers or reversed dates, because nothing prevents them today.
