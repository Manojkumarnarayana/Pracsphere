# Batch 65 — Repeat-Failure Root-Cause & Structural Remediation Governance

## Objective

Batch 65 closes the governance gap after Batch 64 repeat-failure escalation.

A repeat-failure escalation can no longer be resolved with a narrative note alone. Every active repeat-failure escalation must materialize exactly one structural remediation plan that documents root cause, systemic impact, corrective action, preventive controls and measurable success criteria.

The escalation may be resolved only after the structural remediation plan is independently verified.

## Policy

The incident-response policy adds:

- `risk_committee_structural_remediation_due_days`
  - default 14 days
  - range 1–90
- `risk_committee_structural_remediation_approval_due_hours`
  - default 48 hours
  - range 1–168

## Materialization

Every open or acknowledged Batch 64 repeat-failure escalation creates one structural remediation record.

Exactly one structural remediation exists per repeat-failure escalation.

Worker materialization uses `FOR UPDATE SKIP LOCKED`.

## Required plan content

A plan cannot move from `required` to `planned` without:

- root cause;
- systemic impact;
- at least one corrective action;
- at least one preventive control;
- at least one success metric;
- a remediation owner.

## Lifecycle

States:

- `required`
- `planned`
- `approved`
- `completed`
- `verified`

### Planned

A `pulse.manage` actor records root cause, systemic impact, corrective actions, preventive controls and success metrics.

The planner becomes the owner unless another owner is explicitly assigned.

### Approved

A `close.approve` actor approves the plan with written evidence.

The planner cannot approve the same plan.

The Batch 64 repeat-failure escalation acknowledger cannot approve the structural plan.

The ineffective Batch 64 rework-effectiveness reviewer cannot approve the plan.

### Completed

Only the remediation owner may complete an approved plan.

Completion requires written evidence.

### Verified

A `close.approve` actor independently verifies completion.

The verifier must be independent from:

- planner;
- approver;
- completer;
- ineffective rework-effectiveness reviewer;
- source Batch 63 rework verifier.

## Repeat-failure closure gate

Batch 64 repeat-failure escalation resolution is hardened.

Resolution requires:

1. a structural remediation record linked to the escalation;
2. structural remediation status `verified`;
3. the escalation resolver must be different from the structural remediation verifier;
4. the existing Batch 64 rule still prevents the ineffective rework-effectiveness reviewer from resolving their own escalation.

This prevents management escalation from being closed without independently verified systemic remediation.

## Operations summary

PracPulse exposes:

- open structural remediations;
- overdue structural remediations;
- overdue structural-remediation approvals;
- structural remediations awaiting independent verification.

## API

Batch 65 adds:

- `GET /api/v1/pulse/notification-risk-committee-structural-remediations?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-structural-remediations/scan?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-structural-remediations/{id}/plan?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-structural-remediations/{id}/approve?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-structural-remediations/{id}/complete?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-structural-remediations/{id}/verify?legal_entity_id=...`

## Authorization

- list: `pulse.view`
- scan: `pulse.manage`
- plan: `pulse.manage`
- approve: `close.approve`
- complete: `pulse.manage`
- verify: `close.approve`
- repeat-failure resolve remains `close.approve`

## Worker ordering

Batch 65 runs after Batch 64 repeat-failure escalation scanning:

rework effectiveness scan → repeat-failure escalation scan → structural remediation scan.

## Compliance evidence

The evidence bundle includes:

- repeat-failure escalation linkage;
- rework-effectiveness linkage;
- source rework and directive;
- remediation iteration;
- root cause;
- systemic impact;
- corrective actions;
- preventive controls;
- success metrics;
- owner;
- due date;
- approval deadline;
- planner/time;
- approver/time/note;
- completion evidence;
- verifier/time/note;
- creation/update timestamps.

## Migration

Migration sequence advances:

- 048 — assurance rework effectiveness and repeat-failure escalation;
- 049 — structural remediation governance.

## Acceptance criteria

1. every active repeat-failure escalation creates exactly one structural remediation;
2. materialization is idempotent and concurrency-safe;
3. plan requires root cause;
4. plan requires systemic impact;
5. plan requires corrective actions;
6. plan requires preventive controls;
7. plan requires success metrics;
8. plan has an owner;
9. planner cannot approve their own plan;
10. escalation acknowledger cannot approve the structural plan;
11. ineffective rework-effectiveness reviewer cannot approve the plan;
12. only approved plans can be completed;
13. only owner can complete;
14. completion requires written evidence;
15. only completed plans can be verified;
16. verifier is independent from planner, approver and completer;
17. ineffective rework-effectiveness reviewer cannot verify the plan;
18. source rework verifier cannot verify the plan;
19. repeat-failure escalation cannot resolve without verified structural remediation;
20. structural remediation verifier cannot resolve the same escalation;
21. open/overdue/approval-overdue/awaiting-verification counters are exposed;
22. PracPulse exposes policy, register and Plan / Approve / Complete / Verify controls;
23. compliance evidence contains the complete lifecycle;
24. migration sequence advances from 048 to 049.
