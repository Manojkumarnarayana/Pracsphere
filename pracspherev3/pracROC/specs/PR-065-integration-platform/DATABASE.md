# PR-065-integration-platform — DATABASE.md

## 1. Table `integration_outbox_events`

Model `app/models/integration_outbox_event.py` (`IntegrationOutboxEvent`).

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `tenant_id` | UUID, FK `tenants.id` ON DELETE CASCADE, not null | indexed |
| `event_id` | UUID, unique | CloudEvent `id` |
| `event_type` | String(120) | `pracroc.<record_type>.changed` |
| `subject` | String(200) | `<record_type>/<record_id>` |
| `record_type` | String(40) | `compliance_item`, `work_task`, `filing` |
| `record_id` | UUID | indexed; no FK so events survive record deletion |
| `data_json` | Text | CloudEvent `data` (thin) |
| `correlation_id` | String(128) | |
| `status` | String(20) | `PENDING`, `PUBLISHED`, `FAILED`, `DEAD` |
| `attempts` | Integer | |
| `available_at` | timestamptz | next publish time |
| `published_at` | timestamptz | |
| `stream_message_id` | String(64) | Redis stream entry id |
| `last_error` | Text | |
| `created_at`, `updated_at` | timestamptz | `created_at` is the CloudEvent `time` |

Indexes: `ix_integration_outbox_events_tenant_id`, `ix_integration_outbox_events_record_id`,
`ix_integration_outbox_events_status_available (status, available_at)`; unique `uq_integration_outbox_events_event_id`.

---

## 2. Table `integration_service_clients`

Model `app/models/integration_service_client.py` (`IntegrationServiceClient`).

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `tenant_id` | UUID, FK `tenants.id` ON DELETE CASCADE, not null | indexed |
| `client_id` | String(64), unique | `prc_` + 24 hex characters |
| `name` | String(160) | |
| `secret_hash` | String(128) | SHA-256 of the secret (`hash_opaque_token`) |
| `scopes_json` | Text | JSON list, subset of `integration.read` |
| `created_by_user_id` | UUID, FK `users.id` ON DELETE SET NULL | indexed |
| `last_used_at`, `revoked_at` | timestamptz | |
| `created_at`, `updated_at` | timestamptz | |

---

## 3. Indexes on existing tables

`(tenant_id, updated_at)` for the changes feed: `ix_compliance_items_tenant_updated`, `ix_work_tasks_tenant_updated`,
`ix_filing_register_tenant_updated`. Declared in the models' `__table_args__` and created by the migration.

---

## 4. Notes

- Both new tables carry `tenant_id` with an index; every FK has an index and an explicit `ondelete`.
- Published rows are never deleted by the application. A retention job for `PUBLISHED` rows is not built.
- JSON is stored in `Text` columns, as elsewhere in PracROC, so the SQLite test schema matches.

---

## Related

- [MIGRATION.md](MIGRATION.md), [BACKEND.md](BACKEND.md)

_Last reviewed: 2026-10-16 (static review of the working tree)._
