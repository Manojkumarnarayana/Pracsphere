# Batch 70 — Executive Intervention Effectiveness Assurance

## Objective

Batch 70 adds durable effectiveness assurance after Batch 69 executive structural intervention verification.

Batch 69 proves that an executive intervention was implemented as approved. Batch 70 separately proves whether that intervention actually prevents recurrence over a defined observation window.

This preserves the core governance rule:

**implementation verification is not effectiveness assurance.**

## Trigger

Every verified Batch 69 executive structural intervention materializes exactly one Batch 70 effectiveness review.

Materialization is:

- immediate from the Batch 69 verification path;
- unique by executive intervention;
- idempotent;
- worker-backed;
- lock-safe.

## Policy

The incident-response policy adds:

- `risk_committee_executive_intervention_effectiveness_review_days`
  - default: 30 days;
  - range: 1–365 days.

The observation window starts from the intervention `verified_at` timestamp.

## Review lineage

Each effectiveness review retains:

- executive intervention ID;
- persistent structural-failure ID;
- failed structural-rework re-assurance ID;
- structural rework ID;
- source structural-effectiveness review ID;
- structural-remediation ID;
- repeat-failure escalation ID;
- directive ID;
- legal entity ID;
- remediation iteration;
- recurrence key;
- executive decision snapshot.

No source evidence is overwritten.

## Lifecycle

States:

- `pending`;
- `attention_required`;
- `effective`;
- `ineffective`.

### Pending

A verified intervention begins a post-verification observation window.

### Attention required

Matching directive non-compliance during the observation window:

- increments recurrence count;
- stores matching non-compliance IDs;
- records first and last recurrence timestamps;
- changes the review to `attention_required`.

If previously detected matching recurrence evidence is no longer present in the governed query set before finalization, the active review can return to `pending`.

### Effective

An effective decision requires all of the following:

1. the executive intervention remains verified;
2. the full observation window has elapsed;
3. recurrence count is zero;
4. review status is not `attention_required`;
5. recurrence evidence is refreshed again at decision time;
6. the reviewer is independent from intervention lifecycle actors;
7. the reviewer is independent from the entire failed governance chain;
8. written evidence is provided.

### Ineffective

An ineffective decision can be recorded before the observation deadline when evidence demonstrates that the executive intervention failed.

An ineffective final result remains immutable. It does not close the repeat-failure escalation and leaves a further governance response for a later batch.

## Recurrence detection

Batch 70 monitors `ReportNotificationRiskCommitteeDirectiveNonCompliance` after the intervention verification timestamp and through the review deadline.

Candidates are matched using the existing governed recurrence key.

The review records:

- current matching non-compliance IDs;
- recurrence count;
- first recurrence timestamp;
- last recurrence timestamp.

Decision-time recurrence refresh prevents a stale worker scan from allowing an invalid effective result.

## Independence

The Batch 70 reviewer cannot be:

- Batch 69 intervention planner;
- Batch 69 intervention approver;
- Batch 69 intervention completer;
- Batch 69 intervention verifier;
- Batch 68 persistent-failure acknowledger;
- Batch 68 executive decision maker;
- Batch 67 failed re-assurance reviewer;
- Batch 67 structural-rework lifecycle actor;
- Batch 66 structural-effectiveness reviewer;
- Batch 65 structural-remediation lifecycle actor;
- repeat-failure escalation acknowledger.

Batch 70 reuses the Batch 69 failed-chain actor derivation and adds the intervention lifecycle actors themselves.

## Repeat-failure closure gate

Batch 70 extends repeat-failure resolution without weakening earlier paths.

### Path A — Batch 66 succeeds

If Batch 66 structural effectiveness is `effective`, the existing closure path remains valid.

### Path B — Batch 67 succeeds

If Batch 66 is ineffective but Batch 67 structural-rework re-assurance is `effective`, the existing Batch 67 recovery path remains valid.

### Path C — Batch 70 executive intervention succeeds

If Batch 67 re-assurance is `ineffective`, closure requires all of:

1. Batch 68 persistent structural failure exists and is `decided`;
2. Batch 69 executive intervention exists and is `verified`;
3. Batch 70 executive-intervention effectiveness review exists and is `effective`;
4. resolver is not the Batch 68 acknowledgement actor;
5. resolver is not the Batch 68 executive decision actor;
6. resolver is not the Batch 69 intervention verifier;
7. resolver is not the Batch 70 effectiveness reviewer;
8. all earlier closure-segregation rules remain satisfied.

A pending, attention-required or ineffective Batch 70 review cannot unlock closure.

## API

- `GET /api/v1/pulse/notification-risk-committee-executive-intervention-effectiveness`
- `POST /api/v1/pulse/notification-risk-committee-executive-intervention-effectiveness/scan`
- `POST /api/v1/pulse/notification-risk-committee-executive-intervention-effectiveness/{review_id}/decide`

## RBAC

- list: `pulse.view`;
- scan: `pulse.manage`;
- decide: `close.approve`.

Service-level independence is enforced in addition to RBAC.

## Worker ordering

The governance worker now ends this chain with:

`... -> persistent structural failure -> executive structural intervention -> executive intervention effectiveness`

This allows verified interventions to materialize their assurance review before recurrence evaluation.

## Operations summary

PracPulse exposes:

- intervention effectiveness reviews due;
- recurrence attention required;
- ineffective intervention effectiveness reviews.

## Compliance evidence

The evidence bundle includes:

- complete intervention and upstream lineage;
- executive decision snapshot;
- recurrence key;
- review status;
- review deadline;
- observation-window days;
- recurrence count;
- matching non-compliance IDs;
- first/last recurrence timestamps;
- final evidence note;
- reviewer;
- review timestamp;
- creation/update timestamps.

Policy evidence includes the Batch 70 observation-window setting.

## PracPulse UI

The reporting-governance screen adds:

- executive-intervention effectiveness review-days policy;
- effectiveness due / recurrence attention / ineffective counters;
- Executive Intervention Effectiveness Assurance register;
- review due date;
- remediation cycle;
- executive decision snapshot;
- recurrence key/count;
- evidence;
- Effective action after a clean completed window;
- Ineffective action for demonstrated failure.

## Migration

Migration sequence:

- 052 — persistent structural-failure escalation;
- 053 — executive structural intervention;
- 054 — executive intervention effectiveness assurance.

Migration 054 adds one policy field and:

`pulse_report_notification_risk_committee_executive_intervention_effectiveness`.

## Acceptance criteria

1. migration 054 applies after migration 053;
2. effectiveness window defaults to 30 days;
3. policy range 1–365 days is enforced;
4. every verified executive intervention creates exactly one effectiveness review;
5. materialization occurs immediately on verification;
6. worker backfill is idempotent;
7. worker scan uses safe row locking;
8. full upstream lineage is preserved;
9. executive decision snapshot is preserved;
10. recurrence monitoring starts after intervention verification;
11. recurrence monitoring stops at review deadline;
12. matching recurrence IDs are retained;
13. first/last recurrence timestamps are retained;
14. matching recurrence changes active review to attention-required;
15. decision refreshes recurrence evidence immediately before finalization;
16. effective cannot be recorded before the observation window ends;
17. effective cannot be recorded with recurrence evidence;
18. reviewer is independent from all intervention lifecycle actors;
19. reviewer is independent from Batch 65–68 failed-chain actors;
20. ineffective can be recorded before the deadline when supported by evidence;
21. final effectiveness outcomes are immutable;
22. Batch 66 effective closure path remains valid;
23. Batch 67 effective re-assurance closure path remains valid;
24. Batch 67 ineffective path requires decided Batch 68 failure;
25. Batch 67 ineffective path requires verified Batch 69 intervention;
26. Batch 67 ineffective path requires effective Batch 70 assurance;
27. Batch 68 acknowledgement/decision actors cannot resolve that recovery path;
28. Batch 69 intervention verifier cannot resolve that recovery path;
29. Batch 70 reviewer cannot resolve that recovery path;
30. pending/attention-required/ineffective Batch 70 reviews cannot unlock closure;
31. RBAC contracts match the documented permission model;
32. worker counters expose Batch 70 state;
33. operations summary exposes Batch 70 counters;
34. compliance evidence contains complete assurance lineage;
35. PracPulse exposes policy, counters, register and actions;
36. frontend/backend contracts remain aligned.
