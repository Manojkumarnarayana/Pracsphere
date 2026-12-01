# Global Calendar

## Purpose

Global Calendar provides a time-based view across PracWorkOS.

## Calendar Sources

The Calendar may display:

- calendar-native Events
- Task due dates
- Job due dates
- Project milestones
- Service Ticket deadlines
- Approval deadlines
- reminders
- recurring occurrences
- meetings
- birthdays / important dates
- travel plans
- statutory/compliance due dates

## Ownership Principle

Calendar does not automatically own records merely because they appear on the calendar.

Example:

A Job due date remains a field on the Job.

The calendar renders that due date as a calendar item.

## Calendar-Native Events

A true Event record may include:

- title
- description
- start_at
- end_at
- all_day
- timezone
- location
- participants
- recurrence
- linked records
- reminders
- status

## Views

- day
- week
- month
- agenda/list

## Filters

- workspace
- record type
- assignee/owner
- category
- personal/work
- calendar source

## Drag & Drop

If drag-and-drop rescheduling is supported:

- source domain rules must be validated,
- permissions must be checked,
- changes must be audited,
- unsupported record types must be read-only.

## Acceptance Criteria

- dates display in effective timezone,
- source ownership remains intact,
- rescheduling is domain-safe,
- filters are permission aware.
