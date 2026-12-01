# Domain Event Developer Guide

## When to Emit

Emit an event when a meaningful domain fact has occurred.

Examples:

- status transition,
- assignment change,
- due date reached,
- file accepted,
- payment recorded.

## Pattern

Within canonical transaction:

1. validate command,
2. mutate domain state,
3. write outbox event,
4. commit.

## Requirements

- stable event name,
- explicit schema version,
- minimal payload,
- correlation ID,
- actor/workspace references where applicable.

## Tests

Test:

- event emitted on success,
- no event on failed transaction,
- correct event version,
- safe payload,
- idempotent consumer behavior.
