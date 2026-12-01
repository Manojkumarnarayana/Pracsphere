# Batch 82 — Persistent External Oversight Remediation Failure Escalation

## Purpose

Batch 82 governs the condition where Batch 81 external-oversight remediation rework re-assurance is itself ineffective.

At this stage, the original remediation, the rework, and both independent post-verification assurance layers have failed. Batch 82 therefore stops the ordinary remediation loop and creates a persistent-failure escalation requiring independent acknowledgement and an authority-level direction.

## Trigger

Exactly one persistent-failure escalation is created for each Batch 81 re-assurance review with status `ineffective`.

Materialization occurs:

- immediately when the ineffective Batch 81 decision is committed; and
- idempotently through the governance worker.

## Policy

New policy controls:

- `risk_committee_terminal_oversight_persistent_failure_ack_due_hours` — default 4 hours.
- `risk_committee_terminal_oversight_persistent_failure_direction_due_hours` — default 24 hours.

## Lifecycle

`open -> acknowledged -> directed`

## Authority directions

Supported directions:

- `commission_special_independent_investigation`
- `mandate_control_environment_exit`
- `notify_regulator_and_board`

Batch 82 records the authority direction but does not implement it. The next governance layer should operationalize the selected direction.

## Lineage

The escalation preserves:

- Batch 81 re-assurance review
- Batch 80 rework
- Batch 79 failed remediation-effectiveness review
- Batch 78 remediation
- Batch 77 oversight case
- terminal failure
- repeat-failure escalation
- committee directive
- legal entity
- incremented remediation iteration
- recurrence key
- final-disposition snapshot
- external authority type/name snapshot
- referral reference snapshot

## Acknowledgement

Acknowledgement is blocked for actors from the failed governance chain, including:

- Batch 81 reviewer
- Batch 80 planner/approver/completer/verifier
- Batch 79 reviewer
- Batch 78 planner/approver/completer/verifier
- Batch 77 acknowledgement/referral/closure actors

## Direction

The persistent failure must be acknowledged before direction.

The acknowledger cannot issue the authority direction.

The direction actor must also be independent from the failed governance chain.

## API

- `GET /api/v1/pulse/notification-risk-committee-terminal-oversight-persistent-failures`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-persistent-failures/scan`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-persistent-failures/{failure_id}/acknowledge`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-persistent-failures/{failure_id}/direct`

## RBAC

- list: `pulse.view`
- scan: `pulse.manage`
- acknowledge: `pulse.manage`
- direct: `close.approve`

## Worker ordering

`... -> external oversight remediation rework -> rework effectiveness -> persistent external oversight remediation failure`

Worker counters include:

- created
- open
- acknowledged
- directed
- overdue acknowledgements
- overdue directions

## Operations summary

PracPulse exposes:

- open persistent oversight failures
- overdue persistent-failure acknowledgements
- overdue persistent-failure directions
- directed persistent oversight failures

## Compliance evidence

Compliance evidence includes complete Batch 82 lineage, acknowledgement evidence, direction decision, direction rationale and authority snapshots.

## PracPulse

The UI adds:

- 4-hour acknowledgement policy
- 24-hour direction policy
- Persistent External Oversight Remediation Failures register
- overdue acknowledgement and direction indicators
- Acknowledge action
- Issue Direction action
- authority direction and rationale display

## Migration

Migration:

`066_pulse_notification_risk_committee_terminal_oversight_persistent_failure.sql`

Sequence:

`065 -> 066`

## Acceptance criteria

- one persistent-failure escalation per ineffective Batch 81 review
- no escalation for pending/effective Batch 81 reviews
- source Batch 80 rework must remain verified
- immediate and idempotent worker materialization
- SKIP LOCKED worker scan
- policy-driven acknowledgement and direction deadlines
- failed-chain actors cannot acknowledge or direct
- acknowledger cannot issue direction
- only supported authority directions accepted
- API/RBAC/worker/operations/compliance/frontend wiring complete
- external oversight remains unclosable while Batch 81 is ineffective
- migration sequence preserved
