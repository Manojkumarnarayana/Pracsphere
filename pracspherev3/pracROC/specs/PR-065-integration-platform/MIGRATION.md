# PR-065-integration-platform — MIGRATION.md

## 1. Migration

`backend/migrations/versions/0067_integration_platform.py`, revision `0067_integration_platform`, revises
`0066_incorporation_signatories`.

Upgrade:

- creates `integration_outbox_events` and its indexes (`tenant_id`, `record_id`, `(status, available_at)`);
- creates `integration_service_clients` and its indexes (`tenant_id`, `created_by_user_id`);
- creates `ix_compliance_items_tenant_updated`, `ix_work_tasks_tenant_updated`, `ix_filing_register_tenant_updated`
  on `(tenant_id, updated_at)`.

No column is dropped or altered, no raw SQL, no data is rewritten. Downgrade drops the three indexes and the two tables.

```bash
cd backend
.venv/bin/python -m alembic upgrade head        # Linux
```

The audit head pin in `scripts/audit/database_integrity_audit.py` now expects `0067_integration_platform`.

This batch did not apply the migration to any real database. It was verified only through the SQLite test schema
(`Base.metadata.create_all`).

---

## 2. Rollout notes

1. Apply the migration. Index creation on `compliance_items`, `work_tasks` and `filing_register` takes a short lock;
   these tables are small today.
2. Events are written from the moment the new code runs, even before the relay runs; they wait as `PENDING`.
3. Start the relay (see [docs/integration/README.md](../../docs/integration/README.md)).
4. Set `INTEGRATION_EVENTS_ENABLED=false` to stop writing events without a deploy rollback.
5. Rolling back: stop the relay, deploy the previous code, then `alembic downgrade -1` on a reviewed copy first.
   Pending events are lost on downgrade; consumers recover through `/changes` once restored.

---

## Related

- [DATABASE.md](DATABASE.md)

_Last reviewed: 2026-10-16 (static review of the working tree)._
