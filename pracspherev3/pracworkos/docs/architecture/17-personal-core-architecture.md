# Personal Core Architecture

## Core Domains

```text
Personal Overview
Personal Tasks
Personal Calendar
Notes
Personal Files
Goals
Habits
```

## Design Principle

Personal is private-by-default and user-centered.

The backend remains authoritative for:

- privacy
- validation
- record lifecycle
- reminders
- recurrence lineage
- goal/habit calculations

## Relationships

```text
Goal -> Milestones -> Tasks

Habit -> Occurrences/Check-ins

Task -> Reminder/Event

Note -> File / Related Record

Calendar -> Native Event + Rendered Source Dates
```

## Dedicated Workspace Boundary

Personal may show lightweight planning for Health, Finance, Learning or Travel, but detailed records belong to their dedicated workspaces.
