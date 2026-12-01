# Audit & History Storage

## Operational Activity

Operational activity may live in append-oriented activity tables.

## Security Audit

Security-sensitive events may use a distinct audit table.

## Fields

Potential:

- id
- occurred_at
- actor_id
- action
- resource_type
- resource_id
- workspace_id
- request_id
- correlation_id
- metadata
- sensitivity

## Rules

- append-oriented,
- restricted mutation,
- sensitive values redacted,
- retention defined.

## Acceptance Criteria

- audit and activity are distinguishable,
- actor/request lineage is preserved,
- protected fields are not dumped blindly,
- retention is policy-driven.
