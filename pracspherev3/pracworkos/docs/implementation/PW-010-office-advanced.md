# PW-010 — Office Advanced

Implemented:

- Timesheets
- time submission and approval-ready lifecycle
- Meetings
- workspace meeting attendees
- Meeting -> follow-up Task
- Global Calendar Meeting integration
- Communications
- communication visibility
- Automation definitions
- safe automation action registry
- Automation runs
- Activity History
- Office summary reporting
- saved report foundation
- workspace Office settings
- permissions
- Office Advanced web screens
- PostgreSQL migration
- backend tests

## API Base

`/api/v1/office/workspaces/{workspace_id}/advanced`

## Migration

`20260926_0007_office_advanced`

Apply:

```powershell
cd backend
python -m alembic upgrade head
```

## Automation boundary

PW-010 supports safe manual execution through backend actions.

Event-triggered and scheduled delivery are intentionally left for the shared event/worker implementation. Definitions already preserve trigger type and configuration so that later integration does not require replacing the Office model.

## Activity vs Audit

Office Activity is business-operational history.

Security Audit remains separate and will have stronger security, retention and evidence requirements.

## Next

PW-011 — Personal Core: Overview, Tasks, Calendar, Notes, Files, Goals & Habits.
