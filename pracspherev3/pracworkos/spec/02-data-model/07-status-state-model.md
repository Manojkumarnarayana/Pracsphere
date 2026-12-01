# Status & State Model

## Purpose

Status fields must be meaningful domain states, not arbitrary labels with no defined behavior.

## Requirements

Each module with a lifecycle must define:

- allowed states,
- initial state,
- terminal states,
- valid transitions,
- transition permissions,
- transition side effects,
- audit behavior.

## Common Lifecycle Concepts

Not every module must use the same labels, but common concepts include:

- draft
- open
- active
- pending
- blocked
- completed
- resolved
- cancelled
- archived

## Rule

Do not create one global status enum for every domain.

Shared concepts may be standardized, but each module owns its valid lifecycle.

## Transition Audit

Important state transitions should capture:

- old state,
- new state,
- actor,
- timestamp,
- reason/comment where required,
- source/action.
