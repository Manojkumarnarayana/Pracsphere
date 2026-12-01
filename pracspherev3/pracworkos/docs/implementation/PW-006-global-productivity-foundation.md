# PW-006 — Global Productivity Foundation

Status: Implemented by `PW006.ps1`.

## Backend

Implemented:

- Global Productivity backend module
- Inbox Items
- Starred record relations
- Notifications
- Home summary
- My Work provider registry
- Today provider registry
- Calendar provider registry
- permission-safe reference registry
- notification creation service for future domain events
- bounded list APIs
- migration `20260926_0003`
- unit tests

## Global Ownership

### Owned by Global Productivity

- Inbox Item
- Starred relation
- Notification

### Aggregated Only

- My Work
- Today
- Calendar

These surfaces return references to canonical records owned by later domain modules.

## API

```text
GET    /api/v1/global/home
GET    /api/v1/global/my-work
GET    /api/v1/global/today?day=YYYY-MM-DD
GET    /api/v1/global/calendar?start_at=...&end_at=...

GET    /api/v1/global/inbox
POST   /api/v1/global/inbox
PATCH  /api/v1/global/inbox/{item_id}

GET    /api/v1/global/starred
POST   /api/v1/global/starred
DELETE /api/v1/global/starred/{star_id}

GET    /api/v1/global/notifications
POST   /api/v1/global/notifications/{notification_id}/read
POST   /api/v1/global/notifications/read-all
DELETE /api/v1/global/notifications/{notification_id}
```

Notification creation is intentionally a backend service operation rather than a normal end-user create API.

## Web

Replaces the PW-005 placeholders with working global screens:

- Home
- My Work
- Inbox
- Calendar
- Today
- Starred
- Notifications

Inbox supports quick capture and completion.

Inbox Items can be starred using the canonical record type:

```text
global.inbox_item
```

## Security

- all global records are user-scoped,
- no user ID is accepted from web routes for user-owned data,
- Star targets are re-resolved at read time,
- inaccessible targets do not leak cached titles,
- aggregate providers must permission-filter inside the owning domain.

## Deferred

Later batches will register canonical domain providers for:

- Office Tasks/Jobs/Tickets
- Personal Tasks/Reminders
- Health appointments
- Legal hearings/deadlines
- Finance/Billing dates
- Travel events
- other dated/assigned records.
