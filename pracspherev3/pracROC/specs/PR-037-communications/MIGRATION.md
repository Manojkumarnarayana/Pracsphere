# PR-037-communications — MIGRATION.md

## 1. Purpose

What Alembic revision `0037_communications` creates, how it sits in the migration chain, what `downgrade()` removes,
the commands a reviewer runs, and the safety notes for applying or rolling it back. Everything below was read from
`backend/migrations/versions/0037_communications.py` and the model files on 2026-10-03. No command was executed.
The original stub recorded only the revision and its predecessor; both are preserved in section 2.

---

## 2. Revision

| Item | Value |
| --- | --- |
| File | `backend/migrations/versions/0037_communications.py` |
| `revision` | `0037_communications` |
| `down_revision` | `0036_schemes` |
| `branch_labels` / `depends_on` | `None` / `None` |
| Docstring | `PR-037 communications`, Create Date `2026-10-01` |
| Revised by | `0038_billing` (`down_revision = "0037_communications"`) |
| Alembic config | `backend/alembic.ini` (`script_location = migrations`); `backend/migrations/env.py` sets `sqlalchemy.url` from `settings.database_url`, `target_metadata = Base.metadata`, `compare_type=True` |

Chain position:

```text
0035_regulatory_updates → 0036_schemes → 0037_communications → 0038_billing → … → 0051_release_acceptance
                                                                                  → nine 0052_* revisions
                                                                                  → 0053_mockscreen_merge (merge head)
```

No later revision alters the four communication tables. `0052_clients_workspace` adds
`client_contacts.communication_preference`, which is a client-master column, not part of this module.

---

## 3. Tables created by `upgrade()`

Four `op.create_table` calls, in dependency order. Full column tables are in `DATABASE.md` sections 3–6; this
section lists what the migration itself declares.

### 3.1 `communication_threads`

| Column | Type | Nullable | Server default |
| --- | --- | --- | --- |
| `id` | `UUID` | no | — (PK) |
| `tenant_id` | `UUID` | no | — |
| `entity_id` | `UUID` | yes | — |
| `subject` | `String(320)` | no | — |
| `channel` | `String(40)` | no | `'EMAIL'` |
| `status` | `String(40)` | no | `'OPEN'` |
| `priority` | `String(40)` | no | `'NORMAL'` |
| `linked_reference_type` | `String(80)` | yes | — |
| `linked_reference_id` | `String(180)` | yes | — |
| `external_thread_reference` | `String(220)` | yes | — |
| `provider_name` | `String(120)` | yes | — |
| `last_message_at`, `closed_at` | `DateTime(timezone=True)` | yes | — |
| `owner_reference` | `String(180)` | yes | — |
| `notes` | `Text` | yes | — |
| `created_at`, `updated_at` | `DateTime(timezone=True)` | no | `now()` |

### 3.2 `communication_messages`

`id` (PK), `tenant_id`, `thread_id` (both `UUID NOT NULL`), `direction String(40) NOT NULL`,
`channel String(40) NOT NULL`, `status String(40) NOT NULL` server default `'DRAFT'`, `subject String(320)`,
`body_text Text`, `body_html Text`, `sender_name String(240)`, `sender_address String(240)`, five nullable
`DateTime(timezone=True)` columns `scheduled_at`, `sent_at`, `delivered_at`, `read_at`, `received_at`,
`provider_name String(120)`, `external_message_reference String(220)`, `in_reply_to_reference String(220)`,
`document_reference String(180)`, `error_code String(80)`, `error_message Text`, `notes Text`,
`created_at` / `updated_at` `NOT NULL` default `now()`.

### 3.3 `communication_recipients`

`id` (PK), `tenant_id`, `message_id` (both `UUID NOT NULL`), `recipient_type String(20) NOT NULL`,
`name String(240)`, `address String(240) NOT NULL`, `contact_reference_type String(80)`,
`contact_reference_id String(180)`, `created_at` / `updated_at` `NOT NULL` default `now()`.

### 3.4 `communication_history`

`id` (PK), `tenant_id`, `thread_id` (both `UUID NOT NULL`), `event_type String(80) NOT NULL`,
`from_status String(40)`, `to_status String(40)`, `event_at DateTime(timezone=True)`,
`related_reference_type String(80)`, `related_reference_id String(180)`, `notes Text`,
`created_at` / `updated_at` `NOT NULL` default `now()`.

No table is altered. No data is inserted. There are no `op.execute` statements.

---

## 4. Constraints and indexes

### 4.1 Foreign keys (`sa.ForeignKeyConstraint`)

| Table | Column | References | `ondelete` |
| --- | --- | --- | --- |
| `communication_threads` | `tenant_id` | `tenants.id` (created by `0003_multitenancy`) | `CASCADE` |
| `communication_threads` | `entity_id` | `entities.id` (created by `0006_entity_master`) | `SET NULL` |
| `communication_messages` | `tenant_id` | `tenants.id` | `CASCADE` |
| `communication_messages` | `thread_id` | `communication_threads.id` | `CASCADE` |
| `communication_recipients` | `tenant_id` | `tenants.id` | `CASCADE` |
| `communication_recipients` | `message_id` | `communication_messages.id` | `CASCADE` |
| `communication_history` | `tenant_id` | `tenants.id` | `CASCADE` |
| `communication_history` | `thread_id` | `communication_threads.id` | `CASCADE` |

The migration does not name its primary-key or foreign-key constraints. Alembic applies the `NAMING_CONVENTION`
from `backend/app/models/base.py` through `target_metadata`, so the expected physical names are
`pk_<table>` and `fk_<table>_<column>_<referred table>` (for example `fk_communication_threads_tenant_id_tenants`).
Confirm with `\d communication_threads` after an upgrade; the names are derived, not written in the file.

### 4.2 Indexes (`op.create_index`, explicit names)

| # | Index | Table | Column |
| --- | --- | --- | --- |
| 1 | `ix_communication_threads_tenant_id` | `communication_threads` | `tenant_id` |
| 2 | `ix_communication_threads_entity_id` | `communication_threads` | `entity_id` |
| 3 | `ix_communication_threads_status` | `communication_threads` | `status` |
| 4 | `ix_communication_messages_tenant_id` | `communication_messages` | `tenant_id` |
| 5 | `ix_communication_messages_thread_id` | `communication_messages` | `thread_id` |
| 6 | `ix_communication_messages_status` | `communication_messages` | `status` |
| 7 | `ix_communication_recipients_tenant_id` | `communication_recipients` | `tenant_id` |
| 8 | `ix_communication_recipients_message_id` | `communication_recipients` | `message_id` |
| 9 | `ix_communication_history_tenant_id` | `communication_history` | `tenant_id` |
| 10 | `ix_communication_history_thread_id` | `communication_history` | `thread_id` |

No unique constraints and no check constraints are created.

### 4.3 Model / migration drift

- Indexes 3 and 6 (`status`) exist only in the migration; `CommunicationThread.status` and
  `CommunicationMessage.status` do not set `index=True`. Because `env.py` configures autogenerate with the models'
  metadata, `alembic revision --autogenerate` would propose dropping both. Either add `index=True` to the two
  models or accept the drift knowingly; do not let an autogenerated revision drop them by accident.
- The models use Python-side defaults (`default="EMAIL"`, `"OPEN"`, `"NORMAL"`, `"DRAFT"`) and the migration uses
  `server_default` with the same values; `created_at` / `updated_at` have a Python `datetime.utcnow` default in
  `TimestampMixin` and `now()` in the migration. Values agree; the mechanisms differ.

---

## 5. `downgrade()`

```python
def downgrade():
    op.drop_table("communication_history")
    op.drop_table("communication_recipients")
    op.drop_table("communication_messages")
    op.drop_table("communication_threads")
```

- Drops the four tables in reverse dependency order; indexes and constraints go with their tables.
- Destroys every thread, message, recipient and history row for every tenant. There is no export step.
- Nothing outside this module references these tables with a foreign key (verified by grep across
  `backend/migrations/versions/`), so the drops do not fail on dependent constraints. `backend/app/api/v1/clients.py`
  queries `communication_recipients` / `communication_messages` at runtime and would fail after a downgrade
  until the application is also rolled back.
- `0038_billing` and everything after it must be downgraded first (`alembic downgrade 0036_schemes` does this
  in one run, taking all later revisions with it).

---

## 6. Commands

```bash
cd backend && python -m alembic heads          # expect a single head (0053_mockscreen_merge at the time of review)
cd backend && python -m alembic current
cd backend && python -m alembic upgrade head
cd backend && python -m alembic upgrade 0037_communications   # stop exactly at this revision on an empty database
cd backend && python -m alembic downgrade -1                   # one step back from wherever `current` is
cd backend && python -m alembic downgrade 0036_schemes         # remove this revision and everything after it
```

`scripts/runbackend.py` runs `alembic upgrade head`, then `pytest`, then `uvicorn` in one go; it is not a substitute
for checking `heads` and `current` separately. None of these commands were run in this review.

---

## 7. Data backfill

None. The tables are new and empty after upgrade. There is no seed for channel, status, priority, direction or
recipient-type vocabularies because the columns are free text (`DATABASE.md` section 9); the values the code writes
are listed in `SPEC.md` section 5. Existing `client_contacts`, `entities` and `director_kmp_persons` rows need no
change for the recipient directory, which reads them live.

---

## 8. Rollback and safety notes

1. **Additive upgrade.** Only `CREATE TABLE` / `CREATE INDEX`; existing tables are not rewritten. Creating the
   foreign keys takes a brief lock on `tenants` and `entities` while the constraint is validated (both tables are
   empty of these references, so validation is immediate).
2. **Prerequisites.** `tenants` (`0003_multitenancy`) and `entities` (`0006_entity_master`) must exist; the linear
   chain guarantees this when upgrading from `0036_schemes`.
3. **Destructive downgrade.** Take a database backup before `downgrade` (see `docs/runbooks/BACKUP_RESTORE.md`).
   A downgrade past `0037` removes correspondence that may be compliance evidence; platform rule 6 ("never overwrite
   filing evidence") argues for exporting threads whose `linked_reference_type` names a filing before any rollback.
4. **Tenant deletion.** Because every `tenant_id` FK is `ON DELETE CASCADE`, deleting a `tenants` row removes that
   tenant's communications silently. This is the intended isolation behaviour but has no audit trail of its own.
5. **Entity deletion.** `entity_id` is `SET NULL`, so threads survive the deletion of their entity but lose the link;
   the thread's `linked_reference_*` text, if any, is unaffected.
6. **Multiple-head risk.** The repository currently has nine `0052_*` revisions merged by `0053_mockscreen_merge`.
   `alembic heads` must report one head before this or any other revision is applied in an environment.
7. **Planned schema work** (not in this migration): check constraints or enums for the vocabulary columns, a
   `user_id` actor column on `communication_history`, composite `(tenant_id, created_at)` index on
   `communication_messages`, a unique index on `(message_id, lower(address))`, and a versioned template table.
   Each would be a new revision after the current head, never an edit to `0037_communications`.

Related: `DATABASE.md` (column detail and integrity gaps), `docs/database/migrations.md`,
`docs/database/tenancy.md`, `docs/runbooks/BACKUP_RESTORE.md`.
