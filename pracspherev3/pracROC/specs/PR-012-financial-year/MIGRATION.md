# PR-012-financial-year — MIGRATION.md

## 1. Purpose

This document describes the Alembic revision that creates the financial-year schema, how to apply and
reverse it, and what a later revision must add to reach the target design. The revision was read, not
run: no `alembic` command was executed in this review.

---

## 2. Revision

| Field | Value |
| --- | --- |
| File | `backend/migrations/versions/0012_financial_year.py` |
| `revision` | `0012_financial_year` |
| `down_revision` | `0011_auditors_professionals` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Docstring date | 2026-10-01 |
| Next revision | `0013_documents` (its `down_revision` is `0012_financial_year`) |

The chain is linear. `0011_auditors_professionals` must be applied first; it in turn follows
`0010_shareholders`. The tables `tenants` (PR-003) and `entities` (`0006_entity_master`, PR-006) must
exist because this revision references them.

---

## 3. Upgrade

`upgrade()` performs six operations in this order.

1. `op.create_table("entity_financial_years", …)` with columns `id`, `tenant_id`, `entity_id`,
   `fy_label`, `start_date`, `end_date`, `is_current`, `status`, `prior_financial_year_id`,
   `agm_due_date`, `annual_filing_due_date`, `created_at`, `updated_at`.
2. `op.create_index("ix_entity_financial_years_tenant_id", …, ["tenant_id"])`.
3. `op.create_index("ix_entity_financial_years_entity_id", …, ["entity_id"])`.
4. `op.create_table("financial_year_readiness", …)` with columns `id`, `tenant_id`,
   `financial_year_id`, the nine status columns, `created_at`, `updated_at`.
5. `op.create_index("ix_financial_year_readiness_tenant_id", …, ["tenant_id"])`.
6. `op.create_index("ix_financial_year_readiness_financial_year_id", …, ["financial_year_id"])`.

Constraints created inside the two `create_table` calls:

| Table | Constraint | Definition |
| --- | --- | --- |
| `entity_financial_years` | primary key | `id` |
| `entity_financial_years` | foreign key | `tenant_id` → `tenants.id`, `ondelete="CASCADE"` |
| `entity_financial_years` | foreign key | `entity_id` → `entities.id`, `ondelete="CASCADE"` |
| `entity_financial_years` | foreign key | `prior_financial_year_id` → `entity_financial_years.id`, `ondelete="SET NULL"` |
| `entity_financial_years` | `uq_entity_financial_years_tenant_entity_label` | unique `(tenant_id, entity_id, fy_label)` |
| `financial_year_readiness` | primary key | `id` |
| `financial_year_readiness` | foreign key | `tenant_id` → `tenants.id`, `ondelete="CASCADE"` |
| `financial_year_readiness` | foreign key | `financial_year_id` → `entity_financial_years.id`, `ondelete="CASCADE"` |
| `financial_year_readiness` | `uq_financial_year_readiness_tenant_fy` | unique `(tenant_id, financial_year_id)` |

Server defaults set by the revision: `is_current` `false`; `status` `OPEN`; `NOT_STARTED` for
`agm_status`, `financial_statements_status`, `auditor_report_status`, `directors_report_status`,
`aoc4_status`, `mgt7_status`, `overall_status`; `NOT_APPLICABLE` for `mgt7a_status`, `xbrl_status`.
`id`, `created_at` and `updated_at` have no server default; the ORM supplies them.

The primary-key and foreign-key constraints are declared without explicit names.

Column types and nullability are in [DATABASE.md](DATABASE.md).

---

## 4. Downgrade

```python
def downgrade():
    op.drop_table("financial_year_readiness")
    op.drop_table("entity_financial_years")
```

The child table is dropped first, then the parent. The indexes are not dropped explicitly; they go with
their tables. All financial-year and readiness data is lost.

Downgrading this revision alone is only possible when no later revision is applied. Fifteen later
migrations (`0013_documents` onward) create foreign keys to `entity_financial_years.id`; with any of them
in place, `drop_table("entity_financial_years")` is refused by PostgreSQL because dependent constraints
exist. Reverse the later revisions first, in order.

---

## 5. Commands

Run by the team; not executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic current
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0012_financial_year
cd backend && python -m alembic downgrade -1
```

`alembic upgrade 0012_financial_year` stops at this revision, which is the state in which
`alembic downgrade -1` can be used to test its downgrade.

Check after upgrade (psql):

```sql
\d entity_financial_years
\d financial_year_readiness
SELECT indexname FROM pg_indexes
 WHERE tablename IN ('entity_financial_years', 'financial_year_readiness')
 ORDER BY indexname;
```

Development PostgreSQL is published on `127.0.0.1:5436` by `docker-compose.dev.yml`.

---

## 6. Data Backfill

None. The revision creates empty tables. Existing entities get no financial-year rows: the
`auto_create_workspace` flag on `entity_financial_year_settings` (PR-006) is not acted on anywhere, so a
year exists only after an explicit `POST /api/v1/entities/{entity_id}/financial-years`.

A readiness row is created by the API together with each year. A year inserted by other means has no
readiness row until `PUT …/readiness` is called; `GET …/readiness` returns 404 for it in the meantime.

---

## 7. Rollback and Safety Notes

- Take a database backup before upgrading a shared environment. General migration practice is
  documented in [docs/database/migrations.md](../../docs/database/migrations.md).
- `upgrade()` only creates objects and does not touch existing data.
- `downgrade()` is destructive and, once later batches are applied, also blocked by their foreign keys.
- Never edit this revision after it has been applied anywhere. Schema corrections go into a new revision.

---

## 8. Follow-up Revisions Required by the Target Design

Each item needs its own new revision; none exists.

| Change | Requirement |
| --- | --- |
| Index on `entity_financial_years.prior_financial_year_id` | REQ-FY-DB-007 |
| Partial unique index for one current year per entity (existing duplicates must be resolved first) | REQ-FY-DB-008 |
| CHECK `end_date > start_date`; CHECK or reference table for status values (existing rows must be normalised first) | REQ-FY-DB-009 |
| Status / readiness history table | REQ-FY-DB-010 |
| Actor and close / reopen columns | REQ-FY-DB-011 |
| Snapshot storage | REQ-FY-BE-017 |
