# Batch 61 — Assurance Remediation Actions & Closure Verification

## Objective

Batch 61 converts Batch 60 assurance-review decisions into auditable remediation obligations.

A reviewed non-compliance case is not considered operationally complete simply because an assurance reviewer selected a decision. Every reviewed case must generate one follow-up action with ownership, a policy-derived due date, completion evidence and independent verification.

## Decision mapping

Batch 60 assurance decisions map to Batch 61 action types:

- `escalate_owner` → `owner_escalation`
- `require_rework` → `rework`
- `continue_monitoring` → `monitoring`

Exactly one assurance action may exist per non-compliance case.

## Policy

The incident-response policy adds:

- `risk_committee_assurance_action_due_hours`, default 24, range 1–168;
- `risk_committee_assurance_monitoring_due_hours`, default 72, range 1–720.

Owner-escalation and rework actions use the standard action SLA.
Monitoring actions use the monitoring SLA.

The action deadline is calculated from the Batch 60 assurance-review timestamp.

## Lifecycle

Supported states:

- `required`
- `completed`
- `verified`
- `superseded`

### Required

The action is created automatically after a non-compliance case reaches `reviewed`.

Where the underlying committee directive already has an owner, the action inherits that owner.

If no owner exists, a `pulse.manage` actor must claim the action before completion.

### Completed

Only the recorded action owner may complete the action.

Completion requires written evidence.

### Verified

A different `close.approve` actor independently verifies completion.

The action completer cannot verify the same action.

The Batch 60 assurance reviewer cannot verify the remediation action generated from their own assurance decision.

### Superseded

If the underlying non-compliance case resolves before action verification, a required or completed action is superseded with retained evidence.

Verified actions remain immutable historical evidence.

## Operational semantics

Batch 61 actions do not silently:

- rewrite the original committee directive;
- close the non-compliance case;
- alter accepted-risk records;
- extend original directive deadlines.

They are separate execution obligations that provide evidence that assurance direction was acted upon.

## Operations summary

PracPulse exposes:

- open assurance actions;
- overdue assurance actions;
- assurance actions awaiting verification.

## API

Batch 61 adds:

- `GET /api/v1/pulse/notification-risk-committee-assurance-actions?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-actions/scan?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-actions/{id}/claim?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-actions/{id}/complete?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-actions/{id}/verify?legal_entity_id=...`

## Authorization

- list: `pulse.view`
- scan: `pulse.manage`
- claim: `pulse.manage`
- complete: `pulse.manage`
- verify: `close.approve`

## Worker ordering

The worker now runs the Batch 61 assurance-action scan after the Batch 60 non-compliance scan.

This ensures newly reviewed non-compliance cases become actionable obligations in the same worker cycle.

## Compliance evidence

The compliance evidence bundle includes:

- non-compliance case link;
- directive/referral link;
- assurance decision;
- action type;
- status;
- owner;
- due date;
- claim evidence;
- completion evidence;
- independent verification evidence;
- supersession evidence;
- creation/update timestamps.

## Migration

Migration sequence advances:

- 044 — directive non-compliance and assurance review;
- 045 — assurance remediation actions and closure verification.

## Acceptance criteria

1. every reviewed non-compliance case creates exactly one assurance action;
2. escalate-owner maps to owner-escalation;
3. require-rework maps to rework;
4. continue-monitoring maps to monitoring;
5. owner-escalation/rework use the standard action SLA;
6. monitoring uses the monitoring SLA;
7. existing directive ownership is inherited where available;
8. unowned actions can be claimed;
9. actions owned by another user cannot be claimed;
10. only the owner can complete;
11. completion requires written evidence;
12. only completed actions can be verified;
13. action completer cannot verify the same action;
14. assurance reviewer cannot verify the action created from their own decision;
15. resolved non-compliance supersedes non-verified actions;
16. verified actions remain historical evidence;
17. open/overdue/awaiting-verification counters are exposed;
18. worker scanning is idempotent and concurrency-safe;
19. PracPulse exposes policy controls, action register and Claim / Complete / Verify workflow;
20. compliance evidence contains the full assurance-action lifecycle;
21. migration sequence advances from 044 to 045.
