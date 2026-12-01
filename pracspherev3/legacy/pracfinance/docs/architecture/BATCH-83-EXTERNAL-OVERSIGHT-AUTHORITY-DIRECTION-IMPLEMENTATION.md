# Batch 83 — External Oversight Authority Direction Implementation

## Purpose

Batch 83 operationalizes the authority direction selected in Batch 82.

Batch 82 records the independent authority decision after repeated ineffective remediation and re-assurance. Batch 83 converts that decision into a governed implementation lifecycle with independent ownership, approval, completion and verification.

## Trigger

Exactly one authority-direction implementation is created for each Batch 82 persistent external-oversight failure with status `directed`.

Materialization occurs:

- immediately when the Batch 82 direction is issued; and
- idempotently through the governance worker.

## Policy

New policy controls:

- `risk_committee_terminal_oversight_authority_direction_implementation_due_days` — default 14 days.
- `risk_committee_terminal_oversight_authority_direction_approval_due_hours` — default 48 hours.
- `risk_committee_terminal_oversight_authority_direction_verification_due_hours` — default 48 hours.

## Lifecycle

`required -> planned -> approved -> completed -> verified`

## Lineage

The implementation preserves:

- Batch 82 persistent-failure escalation
- Batch 81 re-assurance review
- Batch 80 rework
- Batch 79 failed remediation-effectiveness review
- Batch 78 remediation
- Batch 77 oversight case
- terminal failure
- repeat-failure escalation
- committee directive
- legal entity
- remediation iteration
- recurrence key
- final-disposition snapshot
- external authority type/name snapshot
- referral reference snapshot
- immutable authority-direction snapshot

## Planning

Planning requires:

- implementation scope
- implementation actions
- safeguards
- validation criteria
- accountable owner

The planner and owner must be independent from the complete failed governance chain, including the Batch 82 acknowledger and direction actor.

## Approval

The approver must be independent from the failed governance chain and cannot be the planner.

## Completion

Only the assigned owner may complete the implementation.

Completion records implementation evidence and starts the verification SLA.

## Verification

The verifier must be independent from:

- planner
- approver
- completer
- Batch 82 acknowledgement/direction actors
- all failed Batch 77–81 lifecycle actors

Verification proves implementation only. It does not prove durable effectiveness.

## Supported authority directions

Batch 83 operationalizes the exact Batch 82 direction snapshot:

- `commission_special_independent_investigation`
- `mandate_control_environment_exit`
- `notify_regulator_and_board`

The direction cannot be rewritten during implementation.

## API

- `GET /api/v1/pulse/notification-risk-committee-terminal-oversight-authority-direction-implementations`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-authority-direction-implementations/scan`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-authority-direction-implementations/{implementation_id}/plan`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-authority-direction-implementations/{implementation_id}/approve`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-authority-direction-implementations/{implementation_id}/complete`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-authority-direction-implementations/{implementation_id}/verify`

## RBAC

- list: `pulse.view`
- scan: `pulse.manage`
- plan: `pulse.manage`
- approve: `close.approve`
- complete: `pulse.manage`
- verify: `close.approve`

## Worker ordering

`... -> persistent external oversight remediation failure -> authority direction implementation`

Worker counters include:

- created
- open
- overdue
- overdue approvals
- awaiting verification
- overdue verifications
- verified

## Operations summary

PracPulse exposes:

- open authority-direction implementations
- overdue authority-direction implementations
- awaiting authority-direction verification
- overdue authority-direction verifications

## Compliance evidence

Compliance evidence includes the complete Batch 83 implementation record, immutable direction snapshot, ownership, planning, approval, completion and verification evidence.

## PracPulse

The UI adds:

- implementation due-days policy
- approval deadline policy
- verification deadline policy
- External Oversight Authority Direction Implementations register
- direction snapshot
- Plan / Approve / Complete / Verify actions
- owner and evidence fields
- overdue indicators

## Migration

Migration:

`067_pulse_notification_risk_committee_terminal_oversight_authority_direction_implementation.sql`

Sequence:

`066 -> 067`

## Acceptance criteria

- one implementation per directed Batch 82 persistent failure
- no implementation before direction
- immediate and idempotent worker materialization
- SKIP LOCKED worker scan
- immutable authority-direction snapshot
- policy-driven implementation, approval and verification deadlines
- planner/owner independent from failed governance chain
- planner cannot approve same implementation
- only assigned owner can complete
- verifier independent from implementation actors and failed chain
- API/RBAC/worker/operations/compliance/frontend wiring complete
- migration sequence preserved
