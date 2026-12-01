# Office Advanced Implementation Architecture

PW-010 adds the advanced Office operational layer.

## Timesheets

Time entries can optionally reference canonical Office work using the global record type + ID convention.

Time entry lifecycle:

- DRAFT
- SUBMITTED
- APPROVED
- REJECTED

Approval uses a dedicated permission and decision endpoint.

## Meetings

Meetings are canonical Office meeting records.

They can:

- link to an accessible canonical record,
- include workspace attendees,
- appear in Global Calendar,
- create canonical follow-up Tasks.

## Communications

Communications are Office communication-history records with:

- channel,
- direction,
- visibility,
- occurred time,
- optional client,
- optional canonical record reference.

Client-visible vs internal visibility is explicit.

## Automation

Automation definitions use a safe action registry.

Supported action types in PW-010:

- CREATE_TASK
- CREATE_JOB
- CREATE_TICKET
- ADD_ACTIVITY

Actions execute through backend domain services/repositories and permissions.

PW-010 does not allow:

- arbitrary script execution,
- arbitrary SQL,
- direct browser-side database changes.

Definitions already store trigger type/configuration. Automatic event and scheduler delivery will be connected to the shared event/worker infrastructure in a later platform batch.

## Activity

Office Activity is append-oriented business history.

It is deliberately separate from the deeper security and compliance audit trail.

## Reports

The Office summary report derives metrics from canonical records rather than storing duplicate operational totals.

Metrics include:

- open Tickets,
- open Jobs,
- open Tasks,
- overdue work,
- recorded time,
- billable time,
- upcoming Meetings,
- Communications,
- failed Automation runs.

## Settings

Office settings are workspace-scoped and restricted to an explicit allowlist.

Current keys:

- default_timesheet_billable
- default_meeting_duration_minutes
- communications_default_visibility
- automation_enabled
- reports_default_period_days
