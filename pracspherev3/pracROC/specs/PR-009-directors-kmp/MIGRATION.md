# PR-009-directors-kmp — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration that creates the Directors and KMP schema. It was read, not run:
no statement here is a claim that the migration applies or reverses on a database.

---

## 2. Revision

| Field | Value |
|---|---|
| File | `backend/migrations/versions/0009_directors_kmp.py` |
| Revision ID | `0009_directors_kmp` |
| `down_revision` | `0008_llp_master` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Create date in docstring | 2026-10-01 |
| Next revision in the chain | `0010_shareholders` (its `down_revision` is `0009_directors_kmp`) |

The chain is linear: `0008_llp_master` → `0009_directors_kmp` → `0010_shareholders`.

---

## 3. Prerequisites

The upgrade creates foreign keys to tables from earlier revisions, so these must already exist:

- `tenants` (tenancy batch).
- `entities` (entity master batch).

---

## 4. Tables Created by `upgrade()`

Created in this order.

| # | Table | Columns (besides `id`, `tenant_id`, `created_at`, `updated_at`) |
|---|---|---|
| 1 | `director_kmp_people` | `person_type`, `din`, `name`, `father_name`, `date_of_birth`, `nationality`, `pan`, `passport_number`, `email`, `phone`, `address_line1`, `address_line2`, `city`, `state`, `postal_code`, `country`, `status` |
| 2 | `director_kmp_appointments` | `person_id`, `entity_id`, `designation`, `category`, `appointment_date`, `cessation_date`, `appointment_status`, `related_form`, `related_srn` |
| 3 | `director_kmp_compliance_status` | `person_id`, `din_status`, `dir3_kyc_status`, `dir3_kyc_last_checked`, `dsc_status`, `dsc_expiry_date`, `disqualification_status` |
| 4 | `director_kmp_disclosures` | `person_id`, `entity_id`, `disclosure_type`, `financial_year`, `disclosure_date`, `status`, `document_reference`, `notes` |
| 5 | `other_directorships` | `person_id`, `company_name`, `cin`, `designation`, `appointment_date`, `cessation_date`, `status`, `source` |

No existing table is altered. Column types and nullability are listed in [DATABASE.md](DATABASE.md).

Server defaults set by the migration: `person_type` `DIRECTOR`; `director_kmp_people.status` `ACTIVE`;
`appointment_status` `ACTIVE`; `director_kmp_disclosures.status` `PENDING`; `other_directorships.status` `ACTIVE`.
`id`, `created_at` and `updated_at` have no server default.

---

## 5. Constraints and Indexes Created

Foreign keys (declared without explicit names):

| Table | Column | References | On delete |
|---|---|---|---|
| all five | `tenant_id` | `tenants.id` | CASCADE |
| `director_kmp_appointments` | `person_id` | `director_kmp_people.id` | CASCADE |
| `director_kmp_appointments` | `entity_id` | `entities.id` | CASCADE |
| `director_kmp_compliance_status` | `person_id` | `director_kmp_people.id` | CASCADE |
| `director_kmp_disclosures` | `person_id` | `director_kmp_people.id` | CASCADE |
| `director_kmp_disclosures` | `entity_id` | `entities.id` | SET NULL |
| `other_directorships` | `person_id` | `director_kmp_people.id` | CASCADE |

Unique constraint: `uq_director_kmp_compliance_tenant_person` on `director_kmp_compliance_status`
(`tenant_id`, `person_id`).

Indexes (13, all single-column, non-unique):

```text
ix_director_kmp_people_tenant_id
ix_director_kmp_people_din
ix_director_kmp_people_name
ix_director_kmp_appointments_tenant_id
ix_director_kmp_appointments_person_id
ix_director_kmp_appointments_entity_id
ix_director_kmp_compliance_status_tenant_id
ix_director_kmp_compliance_status_person_id
ix_director_kmp_disclosures_tenant_id
ix_director_kmp_disclosures_person_id
ix_director_kmp_disclosures_entity_id
ix_other_directorships_tenant_id
ix_other_directorships_person_id
```

These names match what the models' `index=True` columns produce under the naming convention
`ix_%(column_0_label)s` in `backend/app/models/base.py`.

---

## 6. Downgrade Behaviour

`downgrade()` drops the five tables in reverse dependency order:

```text
other_directorships
director_kmp_disclosures
director_kmp_compliance_status
director_kmp_appointments
director_kmp_people
```

Indexes and constraints are not dropped explicitly; they go with their tables. The downgrade is destructive:
every person, appointment, status, disclosure and other-directorship row is lost, and there is no data export
step. A downgrade past this revision is only possible after `0010_shareholders` and later revisions have been
downgraded first.

---

## 7. Commands

Not executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0009_directors_kmp
cd backend && python -m alembic downgrade -1
```

`alembic downgrade -1` reverses only the current head; to reverse this revision specifically, downgrade to
`0008_llp_master`:

```bash
cd backend && python -m alembic downgrade 0008_llp_master
```

---

## 8. Data Backfill

None needed. The migration creates empty tables and no earlier batch stored director data. The router creates a
compliance-status row with each person, so no backfill of status rows is required for people created through
the API. People inserted by any other route (seed scripts, imports) need a status row created for them, or
`GET …/compliance-status` returns 404 until the first `PUT`.

---

## 9. Rollback and Safety Notes

1. Take a database backup before downgrading on any environment that holds real data
   (see `docs/runbooks/BACKUP_RESTORE.md`).
2. The cascades mean that deleting a tenant, an entity or a person removes dependent rows in these tables;
   treat such deletes as destructive to statutory history.
3. Do not edit this revision in place once it has been applied anywhere. The planned schema changes below must
   each be a new revision.

---

## 10. Planned Follow-Up Migrations

None of these exists.

| Change | Reason |
|---|---|
| Partial unique index on (`tenant_id`, `din`) where `din` is not null | Prevent duplicate people |
| Check constraints or lookup tables for type and status columns | Controlled value sets |
| Check `cessation_date >= appointment_date` | Date integrity |
| Composite indexes (`tenant_id`, `person_id`) and (`tenant_id`, `entity_id`) | Query paths used by the router |
| `created_by`, `updated_by`, soft-delete columns | Audit and retention |
| History tables for people, appointments and compliance status | Change history |
| Replace `ON DELETE CASCADE` from `entities` with `RESTRICT` | Protect appointment history |
| Foreign keys from `document_reference` / `related_srn` / `financial_year` to their owning tables | Referential integrity with PR-013, PR-022, PR-012 |
