# Global Productivity Provider Architecture

PW-006 implements Global Productivity as a combination of:

1. user-owned global records, and
2. permission-safe references to canonical domain records.

## Owned Global Records

Global Productivity owns:

- Inbox Item
- Starred Record relation
- Notification

## Aggregated Surfaces

Global Productivity does **not** own the canonical records shown in:

- My Work
- Today
- Calendar

Instead, later domain modules register provider functions.

```text
Office Tasks --------\
Office Jobs ----------\
Personal Tasks --------> Global Provider Registry -> My Work / Today / Calendar
Legal Hearings -------/
Health Appointments --/
```

Provider functions receive the current `user_id` and must return only records the user can access.

## Starred References

A Star stores only:

- user ID
- record type
- record ID

It does not store the record title as canonical data.

The target is resolved at read time.

If access is removed, the Star remains but returns an unavailable target without leaking the previous title.

## Inbox

Inbox is intentionally a triage store.

Future conversion workflows may create canonical Tasks, Tickets, Notes or other records, but conversion must create those records through their owning domain service.
