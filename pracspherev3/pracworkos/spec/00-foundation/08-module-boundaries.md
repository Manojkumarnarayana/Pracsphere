# Module Boundaries

## Home

Summarizes global state.

Does not own Projects, Tickets, Jobs, Tasks, Approvals or Events.

## My Work

Aggregates work relevant to the logged-in user.

Does not create duplicate copies of source records.

## Inbox

Captures and triages incoming items.

An Inbox item may be converted into another canonical record.

## Calendar

Owns calendar-specific events.

May reference deadlines and scheduled actions from other modules.

## Today

Aggregates records requiring attention today.

## Starred

Stores user-to-record star relationships.

## Notifications

Stores delivery/read state for notification events.

## Projects

Owns project lifecycle.

## Service Tickets

Owns request/case lifecycle.

## Jobs

Owns structured executable work instances.

## Tasks / Todos

Owns individual action items.

## Recurring

Owns recurrence definitions and execution history.

## Approvals

Owns approval requests, stages and decisions.

## Reports

Owns report definitions, saved reports, schedules and export history where applicable.

## Service Catalog

Owns reusable service definitions.

## Ticket Templates

Owns reusable ticket definitions.

## Job Cards

Owns reusable execution blueprints.

## Documents

Owns file/document metadata and versioning.

## Workspace Modules

Workspace-specific screens may filter, summarize or extend canonical modules but should not create conflicting duplicate record types.
