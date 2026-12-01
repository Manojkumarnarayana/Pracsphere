# PW-011 — Personal Core

Implemented:

- Personal Overview
- Personal Tasks
- subtasks and Goal links
- Personal Calendar events
- Personal Tasks/Events in My Work, Today and Global Calendar
- Personal Notes
- Personal Files reference boundary
- Personal Goals
- Goal milestones
- Personal Habits
- dated Habit check-ins
- derived Habit streaks
- Personal Core permissions
- private-by-default workspace authorization
- Personal Core web screens
- clean wrapped/two-row Personal workspace tabs retained
- PostgreSQL migration
- backend tests

## API Base

`/api/v1/personal/workspaces/{workspace_id}`

## Migration

`20260926_0008_personal_core`

Apply:

```powershell
cd backend
python -m alembic upgrade head
```

## Files boundary

PW-011 deliberately does not create a second file-storage system.

Personal Files can reference a future canonical shared Document or an external URL. Raw upload/storage/version/scanning behavior stays reserved for the shared Documents platform.

## Next

PW-012 — Personal Planning: Expenses, Reminders, Personal Projects, Lists & Health & Wellness.
