# Reminder Model

## Purpose

Reminders are scheduled user-facing prompts tied to a date/time or source record.

## Core Fields

- id
- user_id
- workspace_id
- title
- source_record_type
- source_record_id
- scheduled_at
- timezone
- status
- recurrence_definition_id
- snoozed_until
- completed_at
- channels
- metadata

## Status

- Scheduled
- Triggered
- Snoozed
- Completed
- Cancelled
- Expired

## Source Semantics

Completing a Reminder does not automatically complete the source Task/Appointment/Bill unless explicitly configured.

## Acceptance Criteria

- scheduling and timezone are explicit,
- snooze is supported,
- source record is optional but traceable,
- completion semantics are separate from source completion.
