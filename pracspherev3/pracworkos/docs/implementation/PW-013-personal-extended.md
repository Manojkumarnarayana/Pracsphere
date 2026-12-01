# PW-013 — Personal Extended

Implemented:

- Personal Learning
- learning progress/status tracking
- certificate/shared Document reference boundary
- Personal Travel Plans
- trip dates in Global Calendar
- travel budget/document boundary
- lightweight Personal Finance planning
- upcoming payment Today / Global Calendar integration
- Finance canonical-ownership boundary
- Personal Contacts
- multiple phones/emails/addresses
- birthdays
- Important Dates
- one-time + annual recurrence
- 29-Feb annual occurrence handling
- Important Dates in Today / Global Calendar
- permission-safe global reference resolution
- private-by-default Personal permissions
- Personal Extended web screens
- PostgreSQL migration
- backend tests

## API Base

`/api/v1/personal/workspaces/{workspace_id}/extended`

## Migration

`20260926_0010_personal_extended`

Apply:

```powershell
cd backend
python -m alembic upgrade head
```

## Boundaries

Personal Learning does not replace the Learning workspace.

Travel Plans do not replace the Travel workspace.

Personal Finance does not create a duplicate financial ledger.

## Next

PW-014 — Personal Library & History: Subscriptions, Documents & IDs, Journal, Bookmarks / Links, Wishlist, Recurring & Activity History.
