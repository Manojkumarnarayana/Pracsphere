# Batch 49 — Corrective Action Register, Ownership & Verification

## Objective

Turn Batch 48 postmortem corrective-action statements into tracked operational commitments with ownership, deadlines, completion evidence and independent verification.

Batch 49 does not alter accounting balances, report certification, report-share token handling or provider credential storage.

## Materialization

Corrective actions are created from the `corrective_actions_json` of a final notification postmortem.

Rules:

- draft postmortems do not materialize action rows;
- postmortem finalization materializes missing action rows before commit;
- the worker scan backfills actions for final postmortems created before Batch 49;
- a stable SHA-256 fingerprint derived from postmortem + normalized action title prevents duplicate materialization.

## Corrective action model

Each action records:

- postmortem and incident linkage;
- legal entity;
- action title;
- priority: `normal`, `high` or `critical`;
- status: `open`, `in_progress`, `completed`, `verified` or `waived`;
- owner;
- due timestamp;
- completion evidence and actor;
- verification evidence and actor;
- waiver reason and actor;
- audit timestamps.

## Ownership

Planning can assign the action to the current operator or to a supplied user ID.

A supplied owner must:

1. exist;
2. be active;
3. belong to the same organisation as the action's legal entity.

Terminal actions cannot be replanned.

## Completion and verification

Completion:

- is allowed from `open` or `in_progress`;
- requires a completion note;
- records the completing user and timestamp;
- assigns the action to the completing operator if it was previously unassigned.

Verification:

- requires status `completed`;
- requires a verification note;
- must be performed by a different user from the user who completed the action;
- transitions the action to `verified`.

This provides maker-checker evidence for remediation closure.

## Waiver

An `open`, `in_progress` or `completed` action may be waived with an explicit reason.

A verified action cannot be waived.

## Overdue detection

The worker scans actions after incident SLO processing.

An action is overdue when:

- status is `open` or `in_progress`;
- a due date exists;
- the due date is earlier than the current time.

The scan creates one idempotent `corrective_action_overdue` incident timeline event per action. Repeated scans do not duplicate that event.

## Incident timeline events

Batch 49 adds:

- `corrective_action_created`;
- `corrective_action_planned`;
- `corrective_action_overdue`;
- `corrective_action_completed`;
- `corrective_action_verified`;
- `corrective_action_waived`.

## Operational summary

The incident operations summary now includes:

- open corrective actions;
- overdue corrective actions;
- corrective actions awaiting independent verification.

## API

- `GET /api/v1/pulse/notification-corrective-actions?legal_entity_id=...`
- `POST /api/v1/pulse/notification-corrective-actions/scan?legal_entity_id=...`
- `POST /api/v1/pulse/notification-corrective-actions/{action_id}/plan?legal_entity_id=...`
- `POST /api/v1/pulse/notification-corrective-actions/{action_id}/complete?legal_entity_id=...`
- `POST /api/v1/pulse/notification-corrective-actions/{action_id}/verify?legal_entity_id=...`
- `POST /api/v1/pulse/notification-corrective-actions/{action_id}/waive?legal_entity_id=...`

Optional list status filter:

- `open`;
- `in_progress`;
- `completed`;
- `verified`;
- `waived`.

## Worker ordering

For every legal entity with released distributions:

1. retry/governance processing;
2. delivery anomaly scan;
3. financial-pack acknowledgement scan;
4. incident synthesis/recovery;
5. incident acknowledgement/resolution SLO scan;
6. corrective-action materialization and overdue scan.

## Compliance evidence

The notification compliance evidence bundle includes the corrective-action register with:

- ownership;
- due dates;
- lifecycle status;
- completion evidence;
- verification evidence;
- waiver evidence;
- audit timestamps.

It continues to exclude notification-provider credentials and plaintext report-share tokens.

## Acceptance

Batch 49 is accepted when:

1. final postmortem action statements materialize exactly once;
2. existing final postmortems can be backfilled;
3. draft postmortems do not create action rows;
4. action owners are limited to active users in the entity organisation;
5. due dates require timezone information;
6. terminal actions cannot be replanned;
7. completion requires evidence;
8. verification requires completion;
9. the completer cannot verify the same action;
10. verified actions cannot be waived;
11. overdue events are idempotent;
12. PracPulse shows ownership, deadlines, status and action controls;
13. operations summary shows open, overdue and awaiting-verification counts;
14. compliance evidence includes the corrective-action register;
15. worker ordering includes the corrective-action scan after incident SLO processing.
