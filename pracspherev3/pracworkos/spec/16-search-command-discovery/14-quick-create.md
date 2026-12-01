# Quick Create

## Purpose

Quick Create lets users create common records from a global entry point.

## Potential Record Types

- Task
- Note
- Reminder
- Event
- Project
- Service Ticket
- Job
- Contact
- Expense
- Document upload
- Goal
- Family Task
- Appointment
- Trip

## Flow

1. choose record type,
2. resolve workspace/context,
3. show minimal create form,
4. validate,
5. submit to owning domain,
6. open created record or continue.

## Defaults

Context may prefill:

- workspace
- linked record
- assignee
- date
- source module

Defaults must remain editable where allowed.

## Acceptance Criteria

- Quick Create routes through canonical domain APIs,
- context prefill is supported,
- minimal forms are defined,
- creation does not create duplicate ownership.
