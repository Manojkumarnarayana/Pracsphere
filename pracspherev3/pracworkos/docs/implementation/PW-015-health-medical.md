# PW-015 — Health & Medical Workspace

Implemented:

- Health & Medical Overview
- Providers
- Appointments
- Medicines / Prescription metadata
- Vaccinations
- Vitals
- Lab Reports
- Lab Results with units/reference ranges/source flags
- Scans
- Procedures
- Medical History
- derived Medical Timeline
- Family Health History
- Emergency Info
- Insurance
- shared Health Documents boundary
- Bills / Finance transaction boundary
- Reminders / Alerts
- Today / Global Calendar integration
- permission-safe Starred/global references
- sensitive global preview minimization
- Health & Medical web screens
- PostgreSQL migration
- backend tests

## API Base

`/api/v1/health/workspaces/{workspace_id}`

## Migration

`20260926_0012_health_medical`

Apply:

```powershell
cd backend
python -m alembic upgrade head
```

## Important design rules

- The product stores source information and does not diagnose.
- Units and source reference ranges remain explicit.
- Health global previews do not expose sensitive record detail.
- Raw document bytes remain owned by the shared Documents platform.
- Finance owns canonical financial transactions.

## Next

PW-016 — Finance Workspace: Transactions, Income, Expenses, Budgets, Investments, Loans, Bills, Goals, Net Worth, Cash Flow & Financial Calendar.
