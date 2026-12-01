# Inbox

## Purpose

Inbox is a triage surface for incoming items that require review, classification or action.

## Potential Sources

Inbox items may originate from:

- inbound email integrations,
- forms,
- client requests,
- shared items,
- system-generated triage items,
- imported messages,
- forwarded content,
- integration events.

## Inbox Item Fields

Where applicable:

- id
- source_type
- source_id / external_id
- subject/title
- preview
- sender/source
- received_at
- workspace_id if known
- status
- assigned_to
- linked_record_type
- linked_record_id
- triage_category
- priority
- archived_at

## Suggested Statuses

- unread
- read
- triaged
- converted
- archived

## Triage Actions

Potential actions:

- create Service Ticket
- create Task
- create Job
- create Note
- create Reminder
- link to existing record
- assign
- move to workspace
- archive

## Rules

Inbox is allowed to own inbound-message/triage records.

Once an item creates a canonical business record, the relationship must be explicit.

## Acceptance Criteria

- inbound source remains traceable,
- conversion does not silently duplicate records,
- triage is auditable,
- permissions apply to linked destinations.
