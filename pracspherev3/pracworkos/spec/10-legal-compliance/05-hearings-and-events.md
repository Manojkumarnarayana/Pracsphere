# Hearings & Events

## Purpose

Hearings & Events tracks court, tribunal, authority, meeting and procedural dates.

## Core Fields

- id
- workspace_id
- matter_id
- event_type
- title
- scheduled_at/date
- timezone where timestamp-based
- forum/authority
- bench/officer where applicable
- location / virtual link
- purpose
- status
- outcome
- next_date
- notes
- related_documents
- created_at
- updated_at

## Event Types

Potential:

- Hearing
- Mention
- Conference
- Mediation
- Arbitration Session
- Inspection
- Filing Deadline
- Compliance Meeting
- Other

## Status

- Scheduled
- Completed
- Adjourned
- Cancelled
- Rescheduled

## Acceptance Criteria

- procedural dates are tracked,
- outcome and next date are supported,
- Calendar integration is supported,
- documents can link,
- rescheduling is auditable.
