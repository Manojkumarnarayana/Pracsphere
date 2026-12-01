# Batch 66 — Structural Remediation Effectiveness & Systemic Recurrence Assurance

## Objective

Batch 66 closes the governance gap that remains after Batch 65 structural remediation is independently verified.

Verification proves that the structural remediation was completed and independently checked at a point in time. It does not prove that the redesigned control remains effective after deployment. Batch 66 therefore creates a separate post-verification effectiveness review with a defined observation window and recurrence monitoring.

A repeat-failure escalation can no longer be resolved merely because the structural remediation reached `verified`. Resolution requires a completed Batch 66 structural-effectiveness review with an `effective` outcome.

## Governance principle

The Batch 66 review is intentionally separate from:

- Batch 62 assurance-action effectiveness;
- Batch 64 assurance-rework effectiveness;
- Batch 65 structural-remediation verification.

Those controls test different stages. Batch 66 specifically tests whether the systemic control redesign remains effective after independent verification.

## Policy

The incident-response policy adds:

- `risk_committee_structural_effectiveness_review_days`
  - default: 30 days;
  - range: 1–365 days.

The observation window begins at the Batch 65 structural-remediation `verified_at` timestamp.

## Materialization

Every Batch 65 structural remediation in status `verified` materializes exactly one structural-effectiveness review.

Materialization is:

- idempotent;
- unique by `structural_remediation_id`;
- safe for repeated worker scans;
- concurrency-protected by row locking and `FOR UPDATE SKIP LOCKED` in the worker scan path.

The review copies and retains:

- structural remediation ID;
- repeat-failure escalation ID;
- source rework-effectiveness review ID;
- directive ID;
- legal entity ID;
- remediation iteration;
- recurrence key;
- observation-window duration;
- review deadline.

## Recurrence lineage

The structural-effectiveness review inherits the recurrence key from the source Batch 64 rework-effectiveness review.

That lineage preserves the original governed failure signature across:

1. directive non-compliance;
2. assurance action;
3. assurance action effectiveness;
4. rework;
5. rework effectiveness;
6. repeat-failure escalation;
7. structural remediation;
8. structural remediation effectiveness.

The worker scans later directive non-compliance records occurring:

- after structural remediation verification; and
- on or before the structural-effectiveness review deadline.

Each candidate is matched using the existing recurrence-key function. Matching cases are retained by ID in `recurrence_noncompliance_ids_json`.

## Lifecycle

Structural-effectiveness review states are:

- `pending`;
- `attention_required`;
- `effective`;
- `ineffective`.

### Pending

A newly materialized review starts as `pending`.

### Attention required

When one or more matching directive non-compliance cases occur within the observation window:

- recurrence count is updated;
- matching case IDs are retained;
- first and last recurrence timestamps are recorded;
- status becomes `attention_required`.

If a scan later finds no matching recurrence within the governed window, a non-final `attention_required` record may return to `pending`.

### Effective

Before any final decision is persisted, recurrence evidence is refreshed from the governed observation window so a stale worker scan cannot permit an incorrect effective decision.

An `effective` outcome requires all of the following:

1. the source structural remediation remains `verified`;
2. the full observation window has completed;
3. recurrence count is zero;
4. status is not `attention_required`;
5. an independent `close.approve` actor records evidence.

### Ineffective

An `ineffective` outcome may be recorded before the observation window ends when evidence demonstrates the structural remediation is not operating effectively.

An ineffective outcome does not close the repeat-failure escalation.

## Segregation of duties

The structural-effectiveness reviewer must be independent from the Batch 65 structural-remediation:

- planner;
- approver;
- completer;
- verifier.

The reviewer must also be independent from:

- the Batch 64 repeat-failure escalation acknowledger; and
- the source Batch 64 rework-effectiveness reviewer.

These restrictions prevent the same actor from designing, approving, executing, verifying and finally assessing the effectiveness of the structural response.

## Repeat-failure closure gate

Batch 66 hardens Batch 64 repeat-failure escalation resolution.

Resolution now requires:

1. the linked Batch 65 structural remediation exists;
2. structural remediation status is `verified`;
3. the linked Batch 66 structural-effectiveness review exists;
4. structural-effectiveness status is `effective`;
5. the structural-remediation verifier is not the escalation resolver;
6. the structural-effectiveness reviewer is not the escalation resolver;
7. the existing rule continues to prevent the ineffective source rework-effectiveness reviewer from resolving their own escalation.

This separates remediation execution, verification, post-remediation effectiveness assurance and final escalation closure.

## Operations summary

PracPulse exposes:

- structural-effectiveness reviews due;
- structural-effectiveness reviews requiring recurrence attention;
- ineffective structural-effectiveness reviews.

These counters are separate from Batch 65 structural-remediation due, approval and verification counters.

## API

Batch 66 adds:

- `GET /api/v1/pulse/notification-risk-committee-structural-effectiveness?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-structural-effectiveness/scan?legal_entity_id=...`
- `POST /api/v1/pulse/notification-risk-committee-structural-effectiveness/{review_id}/decide?legal_entity_id=...`

## Authorization

- list reviews: `pulse.view`;
- scan/materialize/refresh recurrence evidence: `pulse.manage`;
- decide effective/ineffective: `close.approve`;
- repeat-failure escalation resolution remains `close.approve`.

The existing authorization middleware maps `decide` to `close.approve` and otherwise applies the normal PracPulse read/write permissions.

## Worker ordering

Batch 66 extends the governance worker ordering to:

`... -> assurance rework scan -> rework effectiveness scan -> repeat-failure escalation scan -> structural remediation scan -> structural effectiveness scan`

This permits a verified structural remediation to materialize its effectiveness review in the same operational cycle.

## Compliance evidence

The compliance evidence bundle includes the complete structural-effectiveness lifecycle:

- structural remediation linkage;
- repeat-failure escalation linkage;
- source rework-effectiveness linkage;
- directive linkage;
- remediation iteration;
- recurrence key;
- review status;
- observation-window duration;
- review deadline;
- recurrence count;
- matching non-compliance IDs;
- first recurrence timestamp;
- last recurrence timestamp;
- review evidence;
- reviewer identity;
- review timestamp;
- creation and update timestamps.

The incident-response policy evidence also includes the configured structural-effectiveness observation-window duration.

## PracPulse user interface

The reporting-governance screen exposes:

- Structural effectiveness review-days policy;
- Structural effectiveness due / recurrence-attention / ineffective counters;
- Structural Remediation Effectiveness register;
- review deadline;
- remediation cycle;
- status;
- recurrence key;
- recurrence count;
- evidence;
- Effective and Ineffective decision controls.

The Effective control is shown only when the observation window is due and recurrence count is zero. Ineffective remains available while the review is non-final.

## Migration

Migration sequence advances:

- 048 — assurance rework effectiveness and repeat-failure escalation;
- 049 — structural remediation governance;
- 050 — structural remediation effectiveness and systemic recurrence assurance.

Migration 050 adds the policy field and the `pulse_report_notification_risk_committee_structural_effectiveness` table.

## Acceptance criteria

1. migration 050 applies after migration 049;
2. the structural-effectiveness policy defaults to 30 days;
3. policy validation permits only 1–365 days;
4. every verified structural remediation materializes exactly one effectiveness review;
5. unverified structural remediation does not materialize a review;
6. materialization is idempotent;
7. worker scanning is concurrency-safe;
8. the review inherits the source Batch 64 recurrence key;
9. recurrence scanning considers only events after structural-remediation verification;
10. recurrence scanning is bounded by the observation-window deadline;
11. matching non-compliance IDs are retained;
12. recurrence count is maintained from matching evidence;
13. matching recurrence moves a non-final review to `attention_required`;
14. effective cannot be recorded before the observation window completes;
15. effective cannot be recorded with recurrence evidence;
16. ineffective can be recorded with written evidence before the window completes;
17. the reviewer is independent from the structural-remediation planner;
18. the reviewer is independent from the structural-remediation approver;
19. the reviewer is independent from the structural-remediation completer;
20. the reviewer is independent from the structural-remediation verifier;
21. the repeat-failure escalation acknowledger cannot perform the effectiveness review;
22. the source rework-effectiveness reviewer cannot perform the structural-effectiveness review;
23. repeat-failure escalation resolution requires verified structural remediation;
24. repeat-failure escalation resolution additionally requires an effective structural-effectiveness review;
25. the structural-effectiveness reviewer cannot resolve the linked repeat-failure escalation;
26. list/scan/decision endpoints enforce the documented RBAC contract;
27. worker totals expose materialized, recurrence, attention, due and ineffective metrics;
28. PracPulse exposes policy, counters, register and decision actions;
29. compliance evidence includes the complete structural-effectiveness lifecycle;
30. frontend and backend contracts remain aligned.
