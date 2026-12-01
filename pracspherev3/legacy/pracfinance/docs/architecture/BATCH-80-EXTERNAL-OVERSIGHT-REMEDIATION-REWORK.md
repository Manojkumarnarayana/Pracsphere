# Batch 80 — External Oversight Remediation Rework & Independent Verification

## Purpose

Batch 80 governs the next control layer when Batch 79 external-oversight remediation effectiveness is marked ineffective.

A failed post-remediation effectiveness review means the prior externally governed remediation did not durably solve the underlying failure. Batch 80 therefore creates a new, separately governed rework undertaking rather than allowing the failed remediation to be edited in place or treated as closed.

## Trigger

Exactly one rework is created for each Batch 79 effectiveness review with status `ineffective`.

Materialization occurs:

- immediately when the ineffective Batch 79 decision is committed; and
- idempotently through the governance worker.

## Policy

New policy controls:

- `risk_committee_terminal_oversight_remediation_rework_due_days` — default 14 days.
- `risk_committee_terminal_oversight_remediation_rework_approval_due_hours` — default 48 hours.
- `risk_committee_terminal_oversight_remediation_rework_verification_due_hours` — default 48 hours.

## Lifecycle

`required -> planned -> approved -> completed -> verified`

## Lineage

The rework preserves:

- source Batch 79 effectiveness review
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

## Required state

The rework is created only when:

- Batch 79 status is `ineffective`;
- the source Batch 78 remediation remains `verified`;
- the Batch 79 review has a recorded decision timestamp.

## Planning

Planning requires:

- revised root cause
- revised remediation scope
- corrective actions
- preventive controls
- success metrics
- accountable owner

The planner and owner must be independent from:

- Batch 79 effectiveness reviewer
- Batch 78 planner
- Batch 78 approver
- Batch 78 completer
- Batch 78 verifier
- Batch 77 acknowledgement actor
- Batch 77 referral actor
- Batch 77 closure actor

## Approval

Approval requires an actor different from the planner.

The approver must also remain independent from all failed Batch 78/79 and Batch 77 oversight lifecycle actors.

## Completion

Only the assigned rework owner can complete the rework.

Completion records evidence and creates a verification deadline using the policy control.

## Verification

The verifier must be independent from:

- planner
- approver
- completer
- Batch 79 effectiveness reviewer
- Batch 78 remediation lifecycle actors
- Batch 77 oversight lifecycle actors

Verification records evidence and closes the implementation portion of Batch 80.

Verification is implementation evidence only. It does not prove durable effectiveness; a later batch should perform post-verification re-assurance.

## API

- `GET /api/v1/pulse/notification-risk-committee-terminal-oversight-remediation-reworks`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-remediation-reworks/scan`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-remediation-reworks/{rework_id}/plan`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-remediation-reworks/{rework_id}/approve`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-remediation-reworks/{rework_id}/complete`
- `POST /api/v1/pulse/notification-risk-committee-terminal-oversight-remediation-reworks/{rework_id}/verify`

## RBAC

- list: `pulse.view`
- scan: `pulse.manage`
- plan: `pulse.manage`
- approve: `close.approve`
- complete: `pulse.manage`
- verify: `close.approve`

## Worker ordering

`... -> external oversight remediation -> external oversight remediation effectiveness -> external oversight remediation rework`

Worker counters include:

- materialized
- open
- overdue
- overdue approvals
- awaiting verification
- overdue verifications
- verified

## Operations summary

PracPulse exposes:

- open external-oversight remediation reworks
- overdue reworks
- awaiting rework verification
- overdue rework verifications

## Compliance evidence

Compliance evidence includes complete Batch 80 rework lineage, revised root cause/scope, corrective/preventive controls, success metrics, ownership, approvals, completion evidence and verification evidence.

## PracPulse UI

The UI adds:

- rework due-days policy
- approval deadline policy
- verification deadline policy
- External Oversight Remediation Rework register
- Plan / Approve / Complete / Verify actions
- due/approval/verification deadline indicators
- ownership and authority snapshot
- rework evidence

## Migration

Migration:

`064_pulse_notification_risk_committee_terminal_oversight_remediation_rework.sql`

Sequence:

`063 -> 064`

## Acceptance criteria

- one rework per ineffective Batch 79 review
- no rework for pending/effective Batch 79 reviews
- source Batch 78 remediation must remain verified
- immediate and worker materialization are idempotent
- SKIP LOCKED worker scan
- policy-driven due, approval and verification deadlines
- revised root cause/scope plus corrective/preventive controls and metrics required
- planner/owner segregated from failed Batch 78/79 and Batch 77 actors
- planner cannot approve same rework
- only assigned owner can complete
- verifier independent from planner/approver/completer and failed-chain actors
- list/scan/plan/approve/complete/verify RBAC enforced
- worker, operations summary, compliance evidence and PracPulse wired
- migration sequence preserved
