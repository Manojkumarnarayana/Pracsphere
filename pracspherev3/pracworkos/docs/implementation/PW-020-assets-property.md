# PW-020 — Assets & Property Workspace

Implemented:

- Assets & Property Overview
- canonical Asset records
- Properties
- Vehicles
- Equipment / Appliances
- Valuables
- Acquisition / Disposal lifecycle
- ownership vs possession separation
- Ownership Interests
- append-oriented dated/source Valuations
- Maintenance / Service
- Insurance
- Taxes / Charges
- Loans / Liens reference boundary
- Tenancy / Lease legal boundary
- Utilities / Services
- shared Documents boundary
- Warranties
- Reminders / Renewals
- Finance Transaction references
- Rental Income reference foundation
- Today / Global Calendar integration
- permission-safe global reference resolution
- sensitive asset/property preview minimization
- Assets & Property web screens
- PostgreSQL migration
- backend tests

## Migration

`20260926_0017_assets_property`

Apply:

```powershell
cd backend
python -m alembic upgrade head
```

## Canonical ownership boundaries

- Finance owns synchronized financial transactions and detailed loan accounting.
- Legal & Compliance owns detailed contracts, tenancy disputes, liens/mortgages and legal matters.
- Documents owns file storage/versioning.
- Family may reference safe asset summaries but does not own the asset record.

## Next

PW-021 — Learning & Travel Workspaces: Courses, Learning Paths, Skills, Certifications, Study Sessions, Trips, Itinerary, Transport, Accommodation, Travel Documents, Packing, Budget & Travel Timeline.
