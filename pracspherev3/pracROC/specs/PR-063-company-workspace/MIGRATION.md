# PR-063-company-workspace — MIGRATION.md

## 1. Migration

`backend/migrations/versions/0063_user_preferences.py` (revises `0062_incorporation_workflow`).

- Upgrade: creates `user_preferences` with its unique constraint and two indexes.
- Downgrade: drops the indexes and the table. Only screen preferences are lost; users fall back to Overview and focus mode off.
- Plain SQLAlchemy / Alembic operations, no raw SQL and no file paths, so it runs the same on Windows staging and Ubuntu production.

```bash
cd backend
.venv/Scripts/python -m alembic upgrade head      # Windows
# .venv/bin/python -m alembic upgrade head        # Linux
```

## 2. Rollout notes

- Deploy backend and frontend together. A frontend without the endpoint still works: preferences fail quietly and the workspace opens at Overview with no remembered tabs.
- Restart the API after migrating so the new router is loaded.
- `scripts/audit/database_integrity_audit.py` pins the expected head; it was moved to `0063_user_preferences`. A later migration must move it again.

## Related

- [DATABASE.md](DATABASE.md)

_Last reviewed: 2026-10-09 (static review of the working tree)._
