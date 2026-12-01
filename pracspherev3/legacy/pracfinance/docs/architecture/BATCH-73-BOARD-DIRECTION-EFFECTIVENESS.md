# Batch 73 — Board Direction Effectiveness Assurance

## Objective

Batch 73 separates Batch 72 implementation verification from durable effectiveness assurance.

Batch 72 proves that an extraordinary board direction was implemented and independently verified. Batch 73 determines whether that implementation actually prevents recurrence across a governed observation window.

The central control rule is:

**verified implementation is not equivalent to proven effectiveness.**

## Trigger

Every verified Batch 72 board-direction implementation creates exactly one Batch 73 effectiveness review.

Creation is:

- immediate from Batch 72 verification;
- unique by board-direction implementation;
- idempotent;
- worker-backed;
- lock-safe.

## Policy

The incident-response policy adds:

- `risk_committee_board_direction_effectiveness_review_days`
  - default: 60 days;
  - range: 1–365 days.

The observation window begins at the Batch 72 `verified_at` timestamp.

## Assurance lineage

Each review retains:

- board-direction implementation ID;
- Batch 71 board-failure escalation ID;
- Batch 70 executive-intervention effectiveness review ID;
- Batch 69 executive intervention ID;
- Batch 68 persistent structural-failure ID;
- repeat-failure escalation ID;
- directive ID;
- legal entity ID;
- remediation iteration;
- recurrence key;
- executive-decision snapshot;
- board-direction snapshot.

No prior assurance or direction record is mutated.

## Lifecycle

States:

- `pending`;
- `attention_required`;
- `effective`;
- `ineffective`.

### Pending

A verified Batch 72 implementation begins the effectiveness observation window.

### Attention required

Matching directive non-compliance during the observation window:

- increments recurrence count;
- stores matching non-compliance IDs;
- records first and last recurrence timestamps;
- moves the active review to `attention_required`.

### Effective

An effective decision requires:

1. the Batch 72 implementation remains verified;
2. the complete observation window has elapsed;
3. recurrence count is zero;
4. the review is not `attention_required`;
5. recurrence evidence is refreshed again at decision time;
6. reviewer independence from all Batch 72 lifecycle actors;
7. reviewer independence from the full upstream failed-governance chain;
8. written evidence.

### Ineffective

An ineffective decision may be recorded before the deadline when evidence establishes that the board direction failed.

Final outcomes are immutable.

## Recurrence monitoring

Batch 73 monitors matching directive non-compliance after Batch 72 verification and through the review deadline.

Matching uses the existing governed recurrence key.

The review retains:

- recurrence count;
- matching non-compliance IDs;
- first recurrence;
- last recurrence.

Decision-time refresh prevents stale worker data from permitting an invalid effective decision.

## Independence

The Batch 73 reviewer cannot be:

- Batch 72 planner;
- Batch 72 approver;
- Batch 72 completer;
- Batch 72 verifier;
- Batch 71 board-failure acknowledger;
- Batch 71 board-direction actor;
- Batch 70 effectiveness reviewer;
- Batch 69 intervention lifecycle actors;
- Batch 68 persistent-failure acknowledgement/decision actors;
- Batch 67 structural-rework and re-assurance actors;
- Batch 66 structural-effectiveness reviewer;
- Batch 65 structural-remediation actors;
- repeat-failure escalation acknowledger.

## Repeat-failure closure

Batch 73 adds a fourth valid recovery depth without weakening earlier paths.

### Path A

Batch 66 structural effectiveness is `effective`.

### Path B

Batch 66 is ineffective and Batch 67 structural-rework re-assurance is `effective`.

### Path C

Batch 67 is ineffective, Batch 68 is decided, Batch 69 intervention is verified, and Batch 70 assurance is `effective`.

### Path D

If Batch 70 assurance is `ineffective`, closure additionally requires:

1. Batch 71 board-failure escalation is `directed`;
2. Batch 72 board-direction implementation is `verified`;
3. Batch 73 board-direction effectiveness assurance is `effective`;
4. resolver is not the Batch 71 acknowledgement actor;
5. resolver is not the Batch 71 direction actor;
6. resolver is not the Batch 72 verifier;
7. resolver is not the Batch 73 reviewer;
8. all earlier segregation rules remain satisfied.

Pending, attention-required or ineffective Batch 73 assurance cannot unlock closure.

## API

- `GET /api/v1/pulse/notification-risk-committee-board-direction-effectiveness`
- `POST /api/v1/pulse/notification-risk-committee-board-direction-effectiveness/scan`
- `POST /api/v1/pulse/notification-risk-committee-board-direction-effectiveness/{review_id}/decide`

## RBAC

- list: `pulse.view`;
- scan: `pulse.manage`;
- decide: `close.approve`.

## Worker ordering

The governance chain ends this stage with:

`... -> board-level failure escalation -> board-direction implementation -> board-direction effectiveness`

## Operations summary

PracPulse exposes:

- board-direction effectiveness reviews due;
- recurrence attention required;
- ineffective board-direction effectiveness reviews.

## Compliance evidence

The evidence bundle includes:

- complete Batch 68–72 lineage;
- executive-decision snapshot;
- board-direction snapshot;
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

## PracPulse UI

The reporting-governance screen adds:

- Batch 73 observation-window policy;
- due / recurrence-attention / ineffective counters;
- Board Direction Effectiveness Assurance register;
- review due date;
- board-direction snapshot;
- recurrence key/count;
- evidence;
- Effective action after a clean completed window;
- Ineffective action for demonstrated failure.

## Migration

Migration sequence:

- 055 — board-level failure escalation;
- 056 — board-direction implementation;
- 057 — board-direction effectiveness assurance.

## Acceptance criteria

1. migration 057 applies after 056;
2. observation window defaults to 60 days;
3. policy range 1–365 is enforced;
4. every verified Batch 72 implementation creates exactly one review;
5. materialization is immediate;
6. worker materialization is idempotent;
7. worker scans are lock-safe;
8. complete lineage is preserved;
9. executive-decision snapshot is preserved;
10. board-direction snapshot is preserved;
11. recurrence monitoring starts after Batch 72 verification;
12. recurrence monitoring stops at review deadline;
13. matching recurrence IDs are retained;
14. first/last recurrence timestamps are retained;
15. matching recurrence moves active review to attention-required;
16. final decision refreshes recurrence evidence;
17. effective is blocked before observation window completion;
18. effective is blocked by recurrence evidence;
19. reviewer is independent from Batch 72 lifecycle actors;
20. reviewer is independent from upstream failed-chain actors;
21. ineffective can be recorded early with evidence;
22. final outcomes are immutable;
23. earlier Batch 66–70 closure paths remain valid;
24. Batch 70 ineffective recovery requires directed Batch 71 escalation;
25. Batch 70 ineffective recovery requires verified Batch 72 implementation;
26. Batch 70 ineffective recovery requires effective Batch 73 assurance;
27. Batch 71 acknowledgement/direction actors cannot resolve the same escalation;
28. Batch 72 verifier cannot resolve the same escalation;
29. Batch 73 reviewer cannot resolve the same escalation;
30. pending/attention-required/ineffective Batch 73 cannot unlock closure;
31. RBAC contracts match documentation;
32. worker counters expose Batch 73 state;
33. operations summary exposes Batch 73 counters;
34. compliance evidence contains complete assurance lineage;
35. PracPulse exposes policy, counters, register and actions;
36. frontend/backend contracts remain aligned.
