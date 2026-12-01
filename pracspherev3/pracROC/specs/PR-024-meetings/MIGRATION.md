# PR-024-meetings — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration that creates the PR-024 meeting tables, how it sits in the
revision chain, what its `upgrade()` and `downgrade()` functions do, and the safety notes for applying or
reverting it.

It is based on reading the migration file on 2026-10-03. The migration was not run in this review.

---

## 2. Revision

| Item | Value |
| --- | --- |
| File | `backend/migrations/versions/0024_meetings.py` |
| Revision ID | `0024_meetings` |
| `down_revision` | `0023_dsc` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Docstring create date | 2026-10-01 |
| Next revision in the chain | `0025_resolutions_minutes` (its `down_revision` is `0024_meetings`) |

The earlier stub of this file recorded "Revision: 0024_meetings, Previous: 0023_dsc"; both values match
the source.

---

## 3. What `upgrade()` Creates

Four tables, in this order, each followed by its indexes:

```text
meetings
  FK tenant_id          -> tenants.id                 ON DELETE CASCADE
  FK entity_id          -> entities.id                ON DELETE CASCADE
  FK financial_year_id  -> entity_financial_years.id  ON DELETE SET NULL
  ix_meetings_tenant_id, ix_meetings_entity_id, ix_meetings_financial_year_id

meeting_attendees
  FK tenant_id   -> tenants.id   ON DELETE CASCADE
  FK meeting_id  -> meetings.id  ON DELETE CASCADE
  ix_meeting_attendees_tenant_id, ix_meeting_attendees_meeting_id

meeting_agenda_items
  FK tenant_id   -> tenants.id   ON DELETE CASCADE
  FK meeting_id  -> meetings.id  ON DELETE CASCADE
  ix_meeting_agenda_items_tenant_id, ix_meeting_agenda_items_meeting_id

meeting_history
  FK tenant_id   -> tenants.id   ON DELETE CASCADE
  FK meeting_id  -> meetings.id  ON DELETE CASCADE
  ix_meeting_history_tenant_id, ix_meeting_history_meeting_id
```

Server defaults set by the migration:

| Table | Column | Server default |
| --- | --- | --- |
| `meetings` | `mode` | `PHYSICAL` |
| `meetings` | `quorum_status` | `PENDING` |
| `meetings` | `meeting_status` | `SCHEDULED` |
| `meeting_attendees` | `attendance_status` | `INVITED` |
| `meeting_attendees` | `is_proxy` | `sa.false()` |
| `meeting_agenda_items` | `agenda_type` | `GENERAL` |
| `meeting_agenda_items` | `sort_order` | `0` |
| `meeting_agenda_items` | `status` | `PENDING` |

`created_at` and `updated_at` are `NOT NULL` with no server default on all four tables; the ORM supplies
them. `id` has no server default either.

No unique constraint and no check constraint is created. No existing table is altered. Column-level detail
is in [DATABASE.md](DATABASE.md).

---

## 4. Prerequisites

The referenced tables must already exist:

| Table | Created by |
| --- | --- |
| `tenants` | `0003_multitenancy` (PR-003) |
| `entities` | `0006_entity_master` (PR-006) |
| `entity_financial_years` | `0012_financial_year` (PR-012) |

The linear chain guarantees this ordering because `0024_meetings` follows `0023_dsc`.

---

## 5. What `downgrade()` Does

```python
def downgrade():
    op.drop_table("meeting_history")
    op.drop_table("meeting_agenda_items")
    op.drop_table("meeting_attendees")
    op.drop_table("meetings")
```

- The three child tables are dropped before `meetings`, which respects their foreign keys.
- Indexes are not dropped explicitly; dropping a table removes its indexes.
- All meeting, attendee, agenda and history data is lost. There is no data-preserving downgrade.
- Later revisions add tables and columns that reference `meetings.id` (`resolutions.meeting_id` and
  `meeting_minutes` in `0025_resolutions_minutes`; `meeting_minutes_versions` and
  `meeting_minutes_comments` in `0052_meetings_records`). Those revisions must be downgraded first;
  Alembic's ordering does this when stepping down the chain one revision at a time.

---

## 6. Commands

```bash
cd backend
python -m alembic heads
python -m alembic history
python -m alembic upgrade head
python -m alembic downgrade -1
```

To target this revision explicitly:

```bash
cd backend
python -m alembic upgrade 0024_meetings
python -m alembic downgrade 0023_dsc
```

`downgrade -1` steps back one revision from the current database revision, which is `0024_meetings` only
when the database is exactly at this revision.

None of these commands were executed in this review.

---

## 7. State of the Revision Chain at Review Time

At review time the `backend/migrations/versions/` folder contains, after `0051_release_acceptance`,
nine revision files whose `down_revision` is `0051_release_acceptance` (`0052_access_team_fields`,
`0052_clients_workspace`, `0052_compliance_xbrl_validation`, `0052_directors_txn_transfer`,
`0052_documents_slice`, `0052_mca_filing_dsc_ext`, `0052_meetings_records`, `0052_settings_tenant_settings`,
`0052_shell_notifications`), followed by the merge revision `0053_mockscreen_merge`, whose `down_revision`
is the tuple of those nine and whose `upgrade()` and `downgrade()` are empty. Read statically, the chain
therefore has a single head, `0053_mockscreen_merge`. Confirm with `python -m alembic heads` before
upgrading; this was not executed in this review. None of this changes `0024_meetings` itself.

Of those, `0052_meetings_records` is the one related to this module. It does not alter the four PR-024
tables. It creates `meeting_minutes_versions` and `meeting_minutes_comments` (each with a
`meeting_id` foreign key to `meetings.id`, `ON DELETE CASCADE`) and adds nullable columns to
`meeting_minutes`, `resolutions` and `resolution_history`. It belongs to the resolutions-and-minutes
domain documented in [PR-025](../PR-025-resolutions-minutes/README.md).

---

## 8. Data Backfill

None. The migration creates empty tables. No existing data is transformed and no seed data is inserted.

If the target design adds enumerated statuses, a notice table or an actor column on `meeting_history`
(see [DATABASE.md](DATABASE.md) section 11), those changes need a new migration with a backfill for
existing rows — for example mapping free-text `meeting_type` values onto the permitted set. Status: `Planned`.

---

## 9. Rollback and Safety Notes

1. Take a database backup before a downgrade; the downgrade drops the tables and their data.
2. Never edit `0024_meetings.py` after it has been applied to a shared database. Schema changes for this
   module go into a new revision.
3. Because `meetings.entity_id` and every `tenant_id` cascade on delete, deleting an entity or tenant
   removes meeting records. That is a behaviour of the schema, not of this migration run, but it should be
   reviewed before production data is loaded.
4. The migration is additive on upgrade: it does not lock or rewrite existing tables.
5. The generator script `scripts/P024.ps1` ran `alembic upgrade head` as one of its verification steps
   when the batch was first generated. That is a record of what the script does, not evidence about the
   current tree.

---

## 10. Verification Checklist

- [ ] `python -m alembic heads` shows a single head, or the multiple heads are resolved.
- [ ] `python -m alembic upgrade head` completes on an empty database.
- [ ] The four tables and nine indexes exist with the names listed in section 3.
- [ ] `python -m alembic downgrade 0023_dsc` followed by `upgrade head` completes.
- [ ] Server defaults listed in section 3 are present in the database catalogue.

All items are open: nothing was executed in this review.
