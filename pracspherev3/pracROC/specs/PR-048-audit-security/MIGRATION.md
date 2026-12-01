# PR-048-audit-security — MIGRATION.md

## 1. Purpose

Describes the Alembic migration that creates the audit and security tables, what it changes,
how it downgrades, and the operational notes for applying or rolling it back. Values are read
from the migration file; no command was executed in this review.

---

## 2. Revision

| Field | Value |
|---|---|
| File | `backend/migrations/versions/0048_audit_security.py` |
| Docstring | `PR-048 audit and security` — Create Date 2026-10-02 |
| `revision` | `0048_audit_security` |
| `down_revision` | `0047_enterprise_rbac` |
| `branch_labels` / `depends_on` | `None` / `None` |
| Next in chain | `0049_observability` (`backend/migrations/versions/0049_observability.py`, `down_revision = "0048_audit_security"`) |

---

## 3. Tables created (`upgrade()`)

| Order | Table | Columns | Foreign keys |
|---|---|---|---|
| 1 | `security_audit_events` | 26 (`id`, `tenant_id`, `entity_id`, `event_category`, `event_type`, `event_at`, 5 reference columns, `ip_address`, `user_agent`, `module_code`, `target_reference_type`, `target_reference_id`, `action`, `outcome`, `before_json`, `after_json`, `metadata_json`, `previous_event_hash`, `event_hash`, `notes`, `created_at`, `updated_at`) | `tenant_id → tenants.id` CASCADE; `entity_id → entities.id` SET NULL |
| 2 | `security_events` | 27 (`id`, `tenant_id`, `entity_id`, `event_type`, `severity`, `status`, `occurred_at`, `detected_at`, `resolved_at`, 5 reference columns, `ip_address`, `user_agent`, `module_code`, `linked_reference_type`, `linked_reference_id`, `summary`, `details_json`, `assigned_to_reference`, `disposition`, `resolution_notes`, `notes`, `created_at`, `updated_at`) | same two |
| 3 | `access_reviews` | 19 (`id`, `tenant_id`, `review_name`, `review_type`, `status`, `period_start`, `period_end`, `due_date`, `owner_reference`, `reviewer_reference`, `population_count`, `reviewed_count`, `exception_count`, `scope_json`, `findings_json`, `completed_at`, `notes`, `created_at`, `updated_at`) | `tenant_id → tenants.id` CASCADE |
| 4 | `security_history` | 13 (`id`, `tenant_id`, `event_type`, `subject_type`, `subject_reference`, `actor_reference`, `event_at`, `from_status`, `to_status`, `details_json`, `notes`, `created_at`, `updated_at`) | `tenant_id → tenants.id` CASCADE |

Server defaults: `severity 'INFO'`, `status 'OPEN'` (security events); `review_type
'USER_ACCESS'`, `status 'DRAFT'`, three counts `'0'` (access reviews); `created_at` /
`updated_at` `now()` on all four. Primary keys are `postgresql.UUID(as_uuid=True)` with
no server default (the application supplies `uuid4`). No tables are altered.

---

## 4. Constraints and indexes created

Foreign keys are created inline through `sa.ForeignKeyConstraint` and receive names from the
metadata naming convention at creation time (`fk_<table>_<column>_<referred_table>` pattern
in `backend/app/models/base.py`; the migration does not name them explicitly, so confirm
actual names with `\d <table>` after applying).

Explicit indexes (`op.create_index`):

```text
ix_security_audit_events_tenant_id   (tenant_id)
ix_security_audit_events_entity_id   (entity_id)
ix_security_audit_events_category    (event_category)
ix_security_audit_events_event_type  (event_type)
ix_security_events_tenant_id         (tenant_id)
ix_security_events_entity_id         (entity_id)
ix_security_events_severity          (severity)
ix_security_events_status            (status)
ix_access_reviews_tenant_id          (tenant_id)
ix_access_reviews_status             (status)
ix_security_history_tenant_id        (tenant_id)
```

No unique constraints, check constraints, enums, triggers or grants are created.

---

## 5. Downgrade behaviour

```python
def downgrade():
    op.drop_table("security_history")
    op.drop_table("access_reviews")
    op.drop_table("security_events")
    op.drop_table("security_audit_events")
```

Dropping the tables removes their indexes and foreign keys. **All audit evidence, security
events, access reviews and history in the environment are destroyed.** Because other routers
(`auth.py`, `access.py`, `directors_kmp.py`, `settings.py`) insert into
`security_audit_events`, running the application at a code level that includes those writers
against a database downgraded below `0048` will fail on those requests.

---

## 6. Commands (not executed in this review)

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic history -r 0047_enterprise_rbac:0049_observability
cd backend && python -m alembic upgrade head
cd backend && python -m alembic downgrade -1          # only from 0048 as current head
cd backend && python -m alembic downgrade 0047_enterprise_rbac
```

`scripts/runbackend.py` runs the upgrade before tests and uvicorn in the local workflow.

---

## 7. Data backfill

None required: all four tables start empty and the application writes rows going forward.
No historical audit events are reconstructed for actions taken before the migration.
If the hash chain is introduced later, a backfill migration must compute `event_hash` for
existing rows in `created_at` order per tenant (and the first row's `previous_event_hash`
stays null).

---

## 8. Rollback and safety notes

- Pure DDL; no data migration; safe to apply on a live database (four `CREATE TABLE` plus
  indexes; brief locks only on the new tables).
- Take a backup before any downgrade; the downgrade is destructive and audit rows are
  compliance evidence. Prefer leaving the tables in place and rolling back code only.
- Model / migration drift (indexes on category, type, severity, status exist only in the
  migration; `ix_security_audit_events_category` departs from the `ix_<table>_<column>`
  naming) means an Alembic autogenerate diff will propose dropping or renaming them. Do not
  accept such a diff without deciding the canonical declaration.
- Follow-up migrations expected by the target spec: append-only enforcement (trigger or
  grants) for `security_audit_events` and `security_history`; check constraints or lookup
  tables for severity / status / category; composite index `(tenant_id, event_at)`;
  optional `source` column distinguishing manual from automatic audit rows.
- `0049_observability`, `0050_prod_readiness` and `0051_release_acceptance` follow this
  revision linearly; after `0051` the working tree has several `0052_*` revisions that each
  revise `0051_release_acceptance` and are joined by `0053_mockscreen_merge`. A downgrade to
  `0047_enterprise_rbac` on a current database therefore also reverts all of those batches.
