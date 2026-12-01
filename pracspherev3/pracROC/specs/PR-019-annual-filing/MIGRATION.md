# PR-019-annual-filing — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration that creates the annual filing schema. It is based on
reading the migration file on 2026-10-03. The migration was not applied or downgraded in this review.

---

## 2. Revision

| Item | Value |
| --- | --- |
| Revision ID | `0019_annual_filing` |
| `down_revision` (previous) | `0018_validation_engine` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Create date in the docstring | 2026-10-01 |
| File | `backend/migrations/versions/0019_annual_filing.py` |
| Next revision | `0020_event_filing` (its `down_revision` is `0019_annual_filing`) |

The chain is linear: `0018_validation_engine` → `0019_annual_filing` → `0020_event_filing`.

---

## 3. Tables Created

`upgrade()` creates three tables in this order and alters no existing table.

| Order | Table | Columns |
| --- | --- | --- |
| 1 | `annual_filing_workspaces` | `id`, `tenant_id`, `entity_id`, `financial_year_id`, `workspace_status`, `readiness_status`, `agm_status`, `financial_statements_status`, `auditor_report_status`, `directors_report_status`, `aoc4_status`, `mgt7_status`, `mgt7a_status`, `xbrl_applicable`, `xbrl_status`, `notes`, `created_at`, `updated_at` |
| 2 | `annual_filing_checklist_items` | `id`, `tenant_id`, `workspace_id`, `code`, `title`, `category`, `sort_order`, `required`, `completed`, `status`, `related_reference_type`, `related_reference_id`, `notes`, `created_at`, `updated_at` |
| 3 | `annual_filing_history` | `id`, `tenant_id`, `workspace_id`, `event_type`, `from_status`, `to_status`, `event_at`, `user_id`, `notes`, `created_at`, `updated_at` |

Tables that must already exist (created by earlier revisions): `tenants`, `entities`,
`entity_financial_years`, `users`.

Column types and nullability: [DATABASE.md](DATABASE.md).

---

## 4. Constraints and Indexes Created

| Table | Object | Definition |
| --- | --- | --- |
| `annual_filing_workspaces` | primary key | `id` |
| `annual_filing_workspaces` | foreign key | `tenant_id` → `tenants.id` `ON DELETE CASCADE` |
| `annual_filing_workspaces` | foreign key | `entity_id` → `entities.id` `ON DELETE CASCADE` |
| `annual_filing_workspaces` | foreign key | `financial_year_id` → `entity_financial_years.id` `ON DELETE CASCADE` |
| `annual_filing_workspaces` | unique `uq_annual_filing_workspace_tenant_entity_fy` | `tenant_id`, `entity_id`, `financial_year_id` |
| `annual_filing_workspaces` | index `ix_annual_filing_workspaces_tenant_id` | `tenant_id` |
| `annual_filing_workspaces` | index `ix_annual_filing_workspaces_entity_id` | `entity_id` |
| `annual_filing_workspaces` | index `ix_annual_filing_workspaces_financial_year_id` | `financial_year_id` |
| `annual_filing_checklist_items` | primary key | `id` |
| `annual_filing_checklist_items` | foreign key | `tenant_id` → `tenants.id` `ON DELETE CASCADE` |
| `annual_filing_checklist_items` | foreign key | `workspace_id` → `annual_filing_workspaces.id` `ON DELETE CASCADE` |
| `annual_filing_checklist_items` | index `ix_annual_filing_checklist_items_tenant_id` | `tenant_id` |
| `annual_filing_checklist_items` | index `ix_annual_filing_checklist_items_workspace_id` | `workspace_id` |
| `annual_filing_history` | primary key | `id` |
| `annual_filing_history` | foreign key | `tenant_id` → `tenants.id` `ON DELETE CASCADE` |
| `annual_filing_history` | foreign key | `workspace_id` → `annual_filing_workspaces.id` `ON DELETE CASCADE` |
| `annual_filing_history` | foreign key | `user_id` → `users.id` `ON DELETE SET NULL` |
| `annual_filing_history` | index `ix_annual_filing_history_tenant_id` | `tenant_id` |
| `annual_filing_history` | index `ix_annual_filing_history_workspace_id` | `workspace_id` |

Server defaults set by the migration: the ten status columns (`NOT_STARTED`, `NOT_READY`,
`NOT_APPLICABLE` as listed in [DATABASE.md](DATABASE.md)), `xbrl_applicable` false, checklist `sort_order`
`0`, `required` true, `completed` false, `status` `PENDING`. `id`, `created_at` and `updated_at` have no
server default.

Primary keys and foreign keys carry no explicit name in the migration. No check constraint, enum type,
trigger or extension is created.

---

## 5. Downgrade Behaviour

`downgrade()` drops the three tables child-first:

```python
def downgrade():
    op.drop_table("annual_filing_history")
    op.drop_table("annual_filing_checklist_items")
    op.drop_table("annual_filing_workspaces")
```

It does not call `op.drop_index`; the indexes are removed together with their tables. All annual filing
data is lost on downgrade.

`0021_filing_register` adds `filing_register.annual_filing_workspace_id` with a foreign key to
`annual_filing_workspaces.id`. Because the chain is linear, a downgrade reaches `0019` only after `0021`
and `0020` have been downgraded, so that reference is gone before these tables are dropped.

---

## 6. Commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m alembic current
cd backend && python -m alembic downgrade -1
```

To stop exactly at this revision or step back past it:

```bash
cd backend && python -m alembic upgrade 0019_annual_filing
cd backend && python -m alembic downgrade 0018_validation_engine
```

None of these commands was run for this review.

---

## 7. Data Backfill

None is required by this migration: it only adds empty tables.

Backfill needs created by the surrounding design, not handled by any migration:

- Workspaces are not created automatically for existing entity + FY pairs. Each is created through
  `POST /api/v1/annual-filings`.
- `financial_year_readiness` (PR-012) holds the same readiness statuses per FY. If the two records are to
  be unified, a later migration must copy or reconcile them.

---

## 8. Rollback and Safety Notes

- The upgrade is additive and does not lock or rewrite existing tables beyond taking the foreign-key
  references.
- The downgrade is destructive. Take a database backup before downgrading an environment that holds
  annual filing data (see `docs/runbooks/BACKUP_RESTORE.md`).
- A follow-up migration is needed for the target state (check constraints or lookup for statuses, unique
  checklist code per workspace, index on `annual_filing_history.user_id`, link columns to form instances,
  meetings, documents and XBRL workspaces, assignee and due-date columns, non-cascading history). That
  work must be a new revision; `0019_annual_filing` must not be edited once applied anywhere.
- Model and migration agree column by column as read on 2026-10-03; `alembic check` / autogenerate drift
  was not run.
