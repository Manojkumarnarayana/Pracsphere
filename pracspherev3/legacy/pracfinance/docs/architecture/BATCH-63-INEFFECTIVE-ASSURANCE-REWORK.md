# Batch 63 — Ineffective Assurance Rework & Recurrence Remediation

## Objective

Batch 63 turns an `ineffective` Batch 62 assurance-effectiveness decision into a new governed remediation obligation.

The original verified Batch 61 assurance action remains immutable historical evidence. The rework is a separate execution record with its own owner, due date, completion evidence, independent verification and remediation iteration.

## Trigger

A rework is created when a Batch 62 assurance effectiveness review reaches `ineffective`.

Creation occurs immediately in the effectiveness decision transaction and is also backed by an idempotent worker scan.

Exactly one rework may exist per source effectiveness review.

## Policy

The incident-response policy adds:

- `risk_committee_assurance_rework_due_days`
- default: 7 days
- allowed range: 1–90 days

The rework deadline is calculated from the ineffective review timestamp.

## Remediation iteration

Each rework carries a `remediation_iteration`.

The iteration is calculated per directive as one greater than the highest prior assurance-rework iteration for that directive.

This preserves evidence of repeated failed remediation cycles without mutating prior reworks.

## Lifecycle

Supported states:

- `required`
- `completed`
- `verified`

### Required

The new rework inherits the source assurance action owner when available.

If no owner exists, a `pulse.manage` actor must claim the rework.

### Completed

Only the rework owner may complete the rework.

Completion requires written evidence.

### Verified

A `close.approve` actor independently verifies the rework.

The rework completer cannot verify the same rework.

The Batch 62 ineffective-effectiveness reviewer cannot verify the rework created from their own decision.

The verifier of the source Batch 61 assurance action cannot verify the resulting rework.

## Governance semantics

Batch 63 does not reopen or rewrite the original verified assurance action.

It does not erase the ineffective effectiveness decision.

It does not silently close the original non-compliance case or change committee decisions.

Instead, it creates a new remediation record linked to:

- source effectiveness review;
- source assurance action;
- source directive non-compliance case;
- source committee directive.

## Operations summary

PracPulse exposes:

- open assurance reworks;
- overdue assurance reworks;
- assurance reworks awaiting verification.

## API

Batch 63 adds:

- `GET /api/v1/pulse/notification-risk-committee-assurance-reworks?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-reworks/scan?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-reworks/{id}/claim?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-reworks/{id}/complete?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-assurance-reworks/{id}/verify?legal_entity_id=...`

## Authorization

- list: `pulse.view`
- scan: `pulse.manage`
- claim: `pulse.manage`
- complete: `pulse.manage`
- verify: `close.approve`

## Worker ordering

The Batch 63 assurance-rework scan runs after the Batch 62 effectiveness scan.

This allows newly ineffective effectiveness reviews to be materialized into remediation obligations in the same worker cycle.

## Concurrency and idempotency

- unique `source_effectiveness_review_id` prevents duplicate reworks;
- ineffective-review scanning uses `FOR UPDATE SKIP LOCKED`;
- direct decision-time creation and worker-time creation share the same idempotent ensure function.

## PracPulse

PracPulse adds:

- ineffective-assurance rework due-days policy;
- open / overdue / awaiting-verification counters;
- Ineffective Assurance Rework register;
- remediation iteration visibility;
- Claim / Complete / Verify workflow.

## Compliance evidence

Compliance evidence includes:

- source effectiveness review;
- source assurance action;
- non-compliance case;
- directive;
- remediation iteration;
- status and reason;
- owner and due date;
- claim evidence;
- completion evidence;
- independent verification evidence;
- timestamps.

## Migration

Migration sequence advances:

- 046 — assurance action effectiveness and recurrence detection;
- 047 — ineffective assurance rework and recurrence remediation.

## Acceptance criteria

1. only ineffective Batch 62 reviews create assurance reworks;
2. each effectiveness review creates at most one rework;
3. rework is created immediately after an ineffective decision;
4. worker scan safely backfills missing reworks;
5. rework deadline is policy-derived from the review timestamp;
6. rework inherits the source action owner where available;
7. unowned rework can be claimed;
8. a rework owned by another user cannot be claimed;
9. only the owner can complete the rework;
10. completion requires written evidence;
11. only completed reworks can be verified;
12. completer cannot verify the same rework;
13. ineffective-effectiveness reviewer cannot verify the resulting rework;
14. source assurance-action verifier cannot verify the resulting rework;
15. remediation iteration increases per directive;
16. original assurance action remains immutable;
17. original ineffective review remains immutable;
18. open / overdue / awaiting-verification counters are exposed;
19. worker scanning is idempotent and concurrency-safe;
20. PracPulse exposes policy, register and Claim / Complete / Verify workflow;
21. compliance evidence contains the full rework lifecycle;
22. migration sequence advances from 046 to 047.
