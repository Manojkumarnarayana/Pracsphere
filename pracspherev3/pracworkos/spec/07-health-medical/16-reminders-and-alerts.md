# Health Reminders & Alerts

## Purpose

Health Reminders helps the user remember scheduled health actions.

## Potential Reminder Types

- Medicine
- Refill
- Appointment
- Lab Test
- Vaccination
- Follow-Up
- Insurance Renewal
- Document Expiry
- Health Goal

## Core Fields

- id
- workspace_id
- reminder_type
- title
- scheduled_at
- timezone
- recurrence
- linked_record_type/id
- status
- snoozed_until
- notification channels
- created_at
- updated_at

## Important Rule

Reminder completion indicates the user dismissed/completed the reminder action.

It does not automatically prove medical adherence or clinical completion.

## Acceptance Criteria

- health-specific reminder types are supported,
- linked records are supported,
- timezone and recurrence are supported,
- snooze is supported,
- reminder completion semantics are clear.
