# Record Types & Registry

## Purpose

PracWorkOS requires a stable way to identify record categories across modules.

## Record Type Identifier

Each canonical record category should have a stable machine-readable record type.

Examples:

```text
project
service_ticket
job
task
recurring_definition
approval
document
comment
calendar_event
reminder
notification
client
contact
note
goal
habit
journal_entry
bookmark
wishlist_item
```

## Requirements

Record type identifiers must:

- be stable,
- be lowercase,
- use snake_case,
- not depend on UI labels,
- remain compatible across API versions where practical.

## Registry Use Cases

A central record-type registry may support:

- generic relationships,
- search indexing,
- audit events,
- activity timelines,
- starred items,
- notifications,
- comments,
- attachments,
- deep links.

## Rule

The generic record registry must not become an excuse to store all domain records in one untyped table.

Domain-specific records remain in their owning domain models/tables.
