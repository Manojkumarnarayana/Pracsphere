# PR-025-resolutions-minutes — MIGRATION.md

## 1. Purpose

This document describes the two Alembic migrations that build the PR-025 schema, how to apply and reverse them, and the safety points to observe. It is based on reading the migration files; no migration was executed in this review.

---

## 2. Revisions

| Field | Original batch | Meetings slice |
|---|---|---|
| File | `backend/migrations/versions/0025_resolutions_minutes.py` | `backend/migrations/versions/0052_meetings_records.py` |
| Revision | `0025_resolutions_minutes` | `0052_meetings_records` |
| `down_revision` | `0024_meetings` | `0051_release_acceptance` |
| Next revision | `0026_statutory_registers` (`down_revision = "0025_resolutions_minutes"`) | `0053_mockscreen_merge` (merge of nine `0052_*` heads) |
| `branch_labels` / `depends_on` | `None` / `None` | `None` / `None` |
| Docstring create date | 2026-10-01 | 2026-10-03 |

`0025` is part of the linear chain `0024_meetings` → `0025_resolutions_minutes` → `0026_statutory_registers`. `0052_meetings_records` is one of nine sibling revisions that all revise `0051_release_acceptance`; `0053_mockscreen_merge` (empty `upgrade()` / `downgrade()`) joins them into a single head.

---

## 3. Prerequisites

| Referenced table | Created by |
|---|---|
| `tenants` | `0003_multitenancy` (PR-003) |
| `entities` | `0006_entity_master` (PR-006) |
| `meetings` | `0024_meetings` (PR-024) |
| `users` | `0002_authentication` (PR-002); referenced only by `0052` |

---

## 4. Upgrade — `0025_resolutions_minutes`

`upgrade()` creates three tables in this order, each followed by its indexes.

### 4.1 `resolutions`

- Columns: `id`, `tenant_id`, `meeting_id`, `entity_id`, `resolution_number`, `resolution_type`, `resolution_class`, `subject`, `resolution_text`, `passed_on`, `effective_from`, `voting_method`, `votes_for`, `votes_against`, `votes_abstained`, `result`, `filing_required`, `form_code`, `status`, `notes`, `created_at`, `updated_at`.
- Server defaults: `result = 'PENDING'`, `filing_required = false`, `status = 'DRAFT'`.
- Foreign keys: `tenant_id → tenants.id` (`CASCADE`), `meeting_id → meetings.id` (`SET NULL`), `entity_id → entities.id` (`CASCADE`).
- Indexes: `ix_resolutions_tenant_id`, `ix_resolutions_meeting_id`, `ix_resolutions_entity_id`.

### 4.2 `meeting_minutes`

- Columns: `id`, `tenant_id`, `meeting_id`, `minutes_text`, `draft_status`, `review_status`, `approval_status`, `signing_status`, `approved_on`, `signed_on`, `signatory_name`, `document_reference`, `notes`, `created_at`, `updated_at`.
- Server defaults: `draft_status = 'DRAFT'`, `review_status = 'PENDING'`, `approval_status = 'PENDING'`, `signing_status = 'UNSIGNED'`.
- Foreign keys: `tenant_id → tenants.id` (`CASCADE`), `meeting_id → meetings.id` (`CASCADE`).
- Unique constraint: `uq_meeting_minutes_tenant_meeting` on `(tenant_id, meeting_id)`.
- Indexes: `ix_meeting_minutes_tenant_id`, `ix_meeting_minutes_meeting_id`.

### 4.3 `resolution_history`

- Columns: `id`, `tenant_id`, `resolution_id`, `event_type`, `from_status`, `to_status`, `event_at`, `notes`, `created_at`, `updated_at`.
- Foreign keys: `tenant_id → tenants.id` (`CASCADE`), `resolution_id → resolutions.id` (`CASCADE`).
- Indexes: `ix_resolution_history_tenant_id`, `ix_resolution_history_resolution_id`.

`id`, `created_at` and `updated_at` have no server default in these three tables; rows inserted outside the application must supply them.

---

## 5. Upgrade — `0052_meetings_records`

### 5.1 New tables

| Table | Foreign keys | Indexes |
|---|---|---|
| `meeting_minutes_versions` | `tenant_id → tenants.id` (`CASCADE`), `minutes_id → meeting_minutes.id` (`CASCADE`), `meeting_id → meetings.id` (`CASCADE`), `changed_by_user_id → users.id` (`SET NULL`) | `ix_meeting_minutes_versions_tenant_id`, `_minutes_id`, `_meeting_id` |
| `meeting_minutes_comments` | `tenant_id → tenants.id` (`CASCADE`), `minutes_id → meeting_minutes.id` (`CASCADE`), `meeting_id → meetings.id` (`CASCADE`), `author_user_id → users.id` (`SET NULL`) | `ix_meeting_minutes_comments_tenant_id`, `_minutes_id`, `_meeting_id` |

Both tables give `created_at` / `updated_at` `server_default now()`; comments give `status` `server_default 'OPEN'`. Column lists are in [DATABASE.md](DATABASE.md) sections 6 and 7.

### 5.2 Added columns (all nullable, no default)

| Table | Columns |
|---|---|
| `meeting_minutes` | `version_number INTEGER`, `ai_source_reference VARCHAR(120)` |
| `resolutions` | `version_number INTEGER` |
| `resolution_history` | `version_number INTEGER`, `previous_subject VARCHAR(300)`, `previous_resolution_text TEXT`, `actor_name VARCHAR(240)` |

---

## 6. Downgrade

`0025` `downgrade()`:

```python
op.drop_table("resolution_history")
op.drop_table("meeting_minutes")
op.drop_table("resolutions")
```

`0052` `downgrade()` drops the seven added columns, then the three comment indexes and `meeting_minutes_comments`, then the three version indexes and `meeting_minutes_versions`.

Both are destructive: downgrading `0052` deletes every minutes version, review comment, replaced resolution wording and actor name; downgrading `0025` deletes all resolutions, minutes and history. There is no data-preserving downgrade. Step-by-step Alembic downgrades remove `0027_share_capital` (which references `resolutions`) before `0025`.

---

## 7. Commands

Run from `backend/` with the database environment configured. None of these was executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic current
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0025_resolutions_minutes
cd backend && python -m alembic downgrade -1
cd backend && python -m alembic upgrade 0024_meetings:0025_resolutions_minutes --sql
```

`alembic heads` is expected to report the single merge head `0053_mockscreen_merge`; that was not checked by running it.

---

## 8. Data backfill

- `0025`: none; it only creates empty tables.
- `0052`: none performed. Existing minutes and resolutions keep `version_number = NULL`. The router handles this: the first update of legacy minutes writes a `BASELINE` snapshot at version 1 before changing anything, and resolution revisions treat a null version as 1.

Future schema work in [DATABASE.md](DATABASE.md) section 12 must be delivered as new revisions, never by editing `0025` or `0052`:

| Planned change | Backfill needed |
|---|---|
| Numeric vote columns | Parse existing `votes_*` strings; report rows that do not parse |
| Constrained status vocabulary | Map existing free-text values to the agreed set before adding `CHECK` constraints |
| Enforced minutes lifecycle | Derive the state from the four status columns; flag contradictory rows (for example `SIGNED` with `approval_status = PENDING`) for manual review |
| Reviewer / approver user columns | Leave historical rows null; cannot be reconstructed |
| Unique resolution number | Detect and resolve duplicates first |

---

## 9. Rollback and safety notes

1. Take a database backup before upgrading or downgrading in any shared environment (see `docs/runbooks/BACKUP_RESTORE.md`).
2. Do not downgrade past `0052_meetings_records` or `0025_resolutions_minutes` in an environment that holds real minutes or resolutions; both downgrades destroy statutory records or their history.
3. `0052` adds nullable columns without defaults to existing tables, which PostgreSQL applies without rewriting the tables.
4. Restart the API process after upgrading so the router and models match the schema; the router writes the `0052` columns on every resolution and minutes mutation.

---

## 10. Verification after upgrade

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_name IN ('resolutions', 'meeting_minutes', 'resolution_history',
                     'meeting_minutes_versions', 'meeting_minutes_comments');

SELECT table_name, column_name
FROM information_schema.columns
WHERE column_name IN ('version_number', 'ai_source_reference', 'previous_subject',
                      'previous_resolution_text', 'actor_name')
  AND table_name IN ('resolutions', 'meeting_minutes', 'resolution_history');

SELECT conname FROM pg_constraint WHERE conname = 'uq_meeting_minutes_tenant_meeting';
```

Expected: five tables, the seven added columns, thirteen `ix_*` indexes across the five tables and one named unique constraint. These queries were not run in this review.
