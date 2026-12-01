# PW-007 — Office Core

Implemented:

- Clients
- Projects
- Service Tickets
- Jobs
- Tasks
- workspace-scoped Office permissions
- canonical relationships
- Global Productivity providers
- Starred reference resolution
- Office Core web screens
- PostgreSQL migration
- backend tests

API base:

`/api/v1/office/workspaces/{workspace_id}`

Resources:

- `/clients`
- `/projects`
- `/service-tickets`
- `/jobs`
- `/tasks`

Migration:

`20260926_0004_office_core`

After PostgreSQL is running:

```powershell
cd backend
python -m alembic upgrade head
```

Next batch:

PW-008 — Office Operations: Recurring, Approvals, Team & Workload, Calendar & SLA.
