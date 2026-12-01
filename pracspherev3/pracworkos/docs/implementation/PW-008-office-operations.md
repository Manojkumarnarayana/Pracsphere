# PW-008 — Office Operations

Implemented:

- Recurring definitions
- idempotent recurring occurrences
- Task / Job / Ticket generation foundation
- sequential approval stages
- ANY / ALL stage approval modes
- approval decisions
- Team & Workload summaries
- Office operational calendar
- working calendars
- holidays
- working-minute SLA calculations
- SLA policies
- SLA instances
- pause / resume / resolve lifecycle
- web screens
- PostgreSQL migration
- backend tests

## API Base

`/api/v1/office/workspaces/{workspace_id}/operations`

## Migration

`20260926_0005_office_operations`

Apply:

```powershell
cd backend
python -m alembic upgrade head
```

Automatic background recurrence polling is intentionally deferred to the worker/scheduler implementation. PW-008 already provides idempotent occurrence materialization.

Next:

PW-009 — Office Library: Service Catalog, Ticket Templates, Job Cards & Documents.
