# PR-007-company-master — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration of the Company Master batch: what it creates, how it is reversed, and what must be considered before running it against a database that already holds data. It also records the later migration that added the module's history table. It was produced by reading the migration files; no migration was run in this review.

---

## 2. Revision

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0007_company_master.py` |
| `revision` | `0007_company_master` |
| `down_revision` | `0006_entity_master` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Docstring create date | 2026-09-30 |
| Next revision in the chain | `0008_llp_master` (its `down_revision` is `0007_company_master`) |

There is no `0001` revision; the chain starts at `0002_authentication`. It is linear from `0002` to `0051_release_acceptance`. Several `0052_*` revisions branch from `0051_release_acceptance` and are merged by `0053_mockscreen_merge`.

### 2.1 Later migration for this module

| Item | Value |
|---|---|
| File | `backend/migrations/versions/0052_clients_workspace.py` |
| `revision` | `0052_clients_workspace` |
| `down_revision` | `0051_release_acceptance` |
| Company-master content | creates `company_master_history` and its four indexes, besides client-module changes |

---

## 3. Tables created

`0007_company_master` `upgrade()` creates four tables in this order. Nothing is altered and no data is inserted.

| Order | Table | Columns besides `id`, `tenant_id`, `entity_id`, `created_at`, `updated_at` |
|---|---|---|
| 1 | `company_profiles` | `former_name`, `company_category`, `company_class`, `company_sub_category`, `listing_status`, `company_status_detail`, `number_of_members`, `number_of_directors`, `is_section_8`, `is_foreign_company`, `is_small_company`, `is_opc`, `email_domain`, `mca_master_source` |
| 2 | `company_office_history` | `office_type`, `line1`, `line2`, `city`, `state`, `postal_code`, `country`, `effective_from`, `effective_to`, `related_form`, `related_srn` |
| 3 | `company_capital_profiles` | `authorised_capital`, `issued_capital`, `subscribed_capital`, `paid_up_capital`, `equity_face_value`, `preference_face_value`, `equity_share_count`, `preference_share_count` |
| 4 | `company_mca_sync_states` | `sync_status`, `last_synced_at`, `last_source`, `last_error`, `external_reference`, `raw_snapshot_json` |

`0052_clients_workspace` creates `company_master_history` with `event_type`, `field_name`, `field_label`, `old_value`, `new_value`, `mca_value`, `actor_user_id`, `actor_name`, `event_at`, `notes`.

Column types and nullability are listed in [DATABASE.md](DATABASE.md). The migrations and the models agree on every column name, type and length.

---

## 4. Constraints and indexes created

| Table | Unique constraint | Indexes |
|---|---|---|
| `company_profiles` | `uq_company_profiles_tenant_entity (tenant_id, entity_id)` | `ix_company_profiles_tenant_id`, `ix_company_profiles_entity_id` |
| `company_office_history` | none | `ix_company_office_history_tenant_id`, `ix_company_office_history_entity_id` |
| `company_capital_profiles` | `uq_company_capital_profiles_tenant_entity (tenant_id, entity_id)` | `ix_company_capital_profiles_tenant_id`, `ix_company_capital_profiles_entity_id` |
| `company_mca_sync_states` | `uq_company_mca_sync_states_tenant_entity (tenant_id, entity_id)` | `ix_company_mca_sync_states_tenant_id`, `ix_company_mca_sync_states_entity_id` |
| `company_master_history` (`0052`) | none | `ix_company_master_history_tenant_id`, `ix_company_master_history_entity_id`, `ix_company_master_history_actor_user_id`, `ix_company_master_history_event_at` |

Each `0007` table has two foreign keys, declared without explicit names: `tenant_id → tenants.id` and `entity_id → entities.id`, both `ondelete="CASCADE"`. `company_master_history` has the same two plus `actor_user_id → users.id` with `ondelete="SET NULL"`.

Server defaults set by the migrations:

| Column | Server default |
|---|---|
| `company_profiles.is_section_8`, `is_foreign_company`, `is_small_company`, `is_opc` | `false` |
| `company_office_history.office_type` | `REGISTERED` |
| `company_office_history.country` | `India` |
| `company_mca_sync_states.sync_status` | `NOT_SYNCED` |
| `company_master_history.event_at`, `created_at`, `updated_at` | `now()` |

On the four `0007` tables `id`, `created_at` and `updated_at` have no server default; the ORM supplies them.

---

## 5. Downgrade behaviour

```python
def downgrade():
    op.drop_table("company_mca_sync_states")
    op.drop_table("company_capital_profiles")
    op.drop_table("company_office_history")
    op.drop_table("company_profiles")
```

The four tables are dropped in reverse order of creation. The indexes are not dropped explicitly; they go with their tables. Downgrade deletes all company-master data, including registered-office history, and cannot be undone without a backup.

`0052_clients_workspace` `downgrade()` drops the four `company_master_history` indexes and then the table, before reversing its client-module changes.

---

## 6. Prerequisites

- The database must be at `0006_entity_master`: the foreign keys need `tenants` and `entities`.
- PostgreSQL is required (`postgresql.UUID` columns).
- `company_master_history` additionally needs `users` and is only present once `0052_clients_workspace` is applied.

---

## 7. Commands

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0007_company_master
cd backend && python -m alembic downgrade -1
```

`downgrade -1` reverses PR-007 only when the database is exactly at `0007_company_master`. On a database at a later revision use `python -m alembic downgrade 0006_entity_master`, which also reverses every later batch.

None of these commands was run in this review.

---

## 8. Data backfill

The migrations create empty tables and perform no backfill. Existing company entities therefore have no profile, capital profile, sync state or history until one is saved; the API answers 404 for the first three and the comparison reports `NOT_SYNCED`.

Possible backfill, not implemented:

- Seed `company_profiles` from `entities.category`, `entities.entity_class`, `entities.sub_category` and `entities.listing_status` for entities whose type is `COMPANY`, `SECTION_8` or `FOREIGN_COMPANY`.
- Seed `company_capital_profiles` from `entities.authorised_capital` and `entities.paid_up_capital`. These are `String(40)` and need parsing and review before they become numeric values.
- Seed `company_office_history` from the registered address in `entity_addresses`.

Any backfill of statutory data must be reviewed by a person before it is relied on.

---

## 9. Rollback and safety notes

1. Take a database backup before upgrade in any shared environment and before any downgrade.
2. The upgrade only adds tables with foreign keys to `tenants` and `entities`; it does not alter or rewrite any existing table.
3. A downgrade is destructive (section 5). Treat it as a development tool, not a production rollback.
4. Later migrations build on this revision. Do not edit `0007_company_master.py` after it has been applied anywhere; add a new revision instead.
5. Follow-up schema work identified in [DATABASE.md](DATABASE.md) section 12 (sync-state history, check constraints, integer counts, restricted delete behaviour) must arrive as new migrations with their own backfill plan.
