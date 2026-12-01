# PR-040-client-portal — MIGRATION.md

## 1. Purpose

Reference for the Alembic revision that creates the client-portal schema, read from
`backend/migrations/versions/0040_client_portal.py` on 2026-10-03. The original stub recorded only
the revision and its predecessor; both facts are kept below. No migration command was executed in
this review.

---

## 2. Revision

| Field | Value |
| --- | --- |
| File | `backend/migrations/versions/0040_client_portal.py` (166 lines) |
| Docstring | `PR-040 client portal`, Create Date `2026-10-02` |
| `revision` | `0040_client_portal` |
| `down_revision` | `0039_mis_reports` |
| `branch_labels` / `depends_on` | `None` / `None` |
| Revised by | `0041_ai_extraction` (`down_revision = "0040_client_portal"` in `0041_ai_extraction.py`) |
| Chain position | Linear chain `0002_authentication … 0051_release_acceptance` (one revision per feature batch). As of 2026-10-03 the working tree continues with nine parallel `0052_*` revisions off `0051_release_acceptance`, merged by `0053_mockscreen_merge` (a no-op merge revision with a tuple `down_revision`); none of them touches the `client_portal_*` tables |

---

## 3. Tables created (`upgrade()`, in order)

| Order | Table | Columns | Server defaults |
| --- | --- | --- | --- |
| 1 | `client_portal_users` | `id, tenant_id, email, full_name, phone, role, status, client_reference_type, client_reference_id, invited_at, activated_at, last_login_at, notes, created_at, updated_at` | `role='CLIENT_USER'`, `status='INVITED'`, `created_at/updated_at=now()` |
| 2 | `client_portal_entity_access` | `id, tenant_id, portal_user_id, entity_id, can_view_filings, can_view_compliance, can_view_documents, can_view_billing, can_message, module_access_json, notes, created_at, updated_at` | flags `true/true/true/false/true` (`sa.true()` / `sa.false()`), timestamps `now()` |
| 3 | `client_portal_document_shares` | `id, tenant_id, portal_user_id, entity_id, document_reference, document_name, document_type, source_reference_type, source_reference_id, shared_at, expires_at, downloadable, active, notes, created_at, updated_at` | `downloadable=true`, `active=true`, timestamps `now()` |
| 4 | `client_portal_activity` | `id, tenant_id, portal_user_id, activity_type, activity_at, related_reference_type, related_reference_id, ip_reference, user_agent_reference, notes, created_at, updated_at` | timestamps `now()` |

Column types are `postgresql.UUID(as_uuid=True)`, `sa.String(length=…)`, `sa.Text()`, `sa.Boolean()`,
`sa.DateTime(timezone=True)`; see `DATABASE.md` for per-column lengths and nullability. No table is
altered; the migration only creates.

---

## 4. Constraints and indexes created

### Foreign keys

| Table | Column | References | `ondelete` |
| --- | --- | --- | --- |
| `client_portal_users` | `tenant_id` | `tenants.id` | `CASCADE` |
| `client_portal_entity_access` | `tenant_id` | `tenants.id` | `CASCADE` |
| `client_portal_entity_access` | `portal_user_id` | `client_portal_users.id` | `CASCADE` |
| `client_portal_entity_access` | `entity_id` | `entities.id` | `CASCADE` |
| `client_portal_document_shares` | `tenant_id` | `tenants.id` | `CASCADE` |
| `client_portal_document_shares` | `portal_user_id` | `client_portal_users.id` | `CASCADE` |
| `client_portal_document_shares` | `entity_id` | `entities.id` | `SET NULL` |
| `client_portal_activity` | `tenant_id` | `tenants.id` | `CASCADE` |
| `client_portal_activity` | `portal_user_id` | `client_portal_users.id` | `CASCADE` |

FKs are declared inline with `sa.ForeignKeyConstraint([...], [...], ondelete=...)` without explicit
names, so PostgreSQL assigns default names (the model metadata's `fk_%(table_name)s_…` convention
applies only to metadata-created objects, not to this hand-written migration).

### Unique constraints

- `uq_client_portal_user_tenant_email` on `client_portal_users (tenant_id, email)`.
- `uq_client_portal_entity_access_user_entity` on `client_portal_entity_access (portal_user_id, entity_id)`.

### Indexes (`op.create_index`, in order)

```text
ix_client_portal_users_tenant_id              client_portal_users (tenant_id)
ix_client_portal_users_status                 client_portal_users (status)          -- migration only; model has no index on status
ix_client_portal_entity_access_tenant_id      client_portal_entity_access (tenant_id)
ix_client_portal_entity_access_user_id        client_portal_entity_access (portal_user_id)
ix_client_portal_entity_access_entity_id      client_portal_entity_access (entity_id)
ix_client_portal_document_shares_tenant_id    client_portal_document_shares (tenant_id)
ix_client_portal_document_shares_user_id      client_portal_document_shares (portal_user_id)
ix_client_portal_document_shares_entity_id    client_portal_document_shares (entity_id)
ix_client_portal_activity_tenant_id           client_portal_activity (tenant_id)
ix_client_portal_activity_user_id             client_portal_activity (portal_user_id)
```

Naming drift: the models declare `index=True` on `portal_user_id`, which under the metadata
convention `ix_%(column_0_label)s` would be named `ix_<table>_portal_user_id`; the migration uses
`…_user_id`. An `alembic revision --autogenerate` run would therefore propose dropping and
re-creating those three indexes and dropping `ix_client_portal_users_status`. The physical coverage
is the same either way (`DATABASE.md` §7).

---

## 5. Downgrade behaviour

```python
def downgrade():
    op.drop_table("client_portal_activity")
    op.drop_table("client_portal_document_shares")
    op.drop_table("client_portal_entity_access")
    op.drop_table("client_portal_users")
```

Tables are dropped children-first, so no FK ordering problem arises. Dropping a table removes its
indexes and constraints implicitly; no separate `drop_index` calls are needed. **Downgrade destroys
all portal users, grants, shares and activity history** — take a backup before downgrading in any
environment that holds real data.

---

## 6. Commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads          # expect a single head (0053_mockscreen_merge in the working tree on 2026-10-03)
cd backend && python -m alembic current
cd backend && python -m alembic downgrade -1   # only when current == 0040_client_portal
cd backend && python -m alembic upgrade 0040_client_portal
```

`scripts/runbackend.py` runs `alembic upgrade head`, then `pytest`, then `uvicorn app.main:app
--reload` (read from the script's docstring and `run(...)` calls). None of these commands was
executed in this review.

---

## 7. Data backfill needs

None. The migration creates empty tables and all non-null columns either have server defaults
(`role`, `status`, flags, timestamps) or are supplied by the router (`tenant_id`, `email`,
`full_name`, `portal_user_id`, `entity_id`, `document_reference`, `document_name`,
`activity_type`). No existing rows are rewritten and no data from `users`, `clients` or
`documents` is copied.

---

## 8. Rollback and safety notes

- Pre-conditions: `tenants` (PR-003) and `entities` (PR-006) must exist, which the linear chain
  guarantees when upgrading from `0039_mis_reports`.
- The migration is a pure `CREATE TABLE` / `CREATE INDEX` script: no data movement, no long locks
  beyond catalog changes, safe to run during normal operation on PostgreSQL.
- Rollback is `downgrade -1` from `0040_client_portal`; it is destructive (§5). Because
  `0041_ai_extraction` depends on this revision, rolling back `0040` requires rolling back `0041` and
  everything after it first.
- Follow-up migrations the target design will need (all `Planned`, none written): portal credential
  / invitation-token columns; FK from `document_reference` (or a new `document_id`) to `documents`;
  FK from `client_reference_id` to `clients`; CHECK constraints or lookup tables for `role`,
  `status`, `activity_type`; an index on `client_portal_activity (portal_user_id, created_at DESC)`;
  reconciling the index names with the model convention.
- `email` is `String(240)` here while the API schema allows 320 characters; widening the column (or
  tightening the schema) is a candidate for a follow-up revision (`DATABASE.md` §11).

Static review 2026-10-03; migration not applied or tested as part of this document.
