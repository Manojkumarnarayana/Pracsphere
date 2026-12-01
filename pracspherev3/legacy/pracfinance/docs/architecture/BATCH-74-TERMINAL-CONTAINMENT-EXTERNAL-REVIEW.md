# Batch 74 — Failed Board-Direction Containment & Independent External Review

## Objective

Batch 74 governs the terminal failure case created when Batch 73 concludes that the extraordinary board direction itself is ineffective.

This stage deliberately avoids another ordinary remediation loop. It requires immediate containment, independent external review, receipt of an external report, and a separately governed terminal disposition.

The repeat-failure escalation remains open throughout Batch 74.

## Trigger

Every Batch 73 board-direction effectiveness review finalized as `ineffective` creates exactly one terminal failure review.

Materialization is:

- immediate from the Batch 73 decision path;
- unique by Batch 73 source review;
- idempotent;
- worker-backed;
- protected by row locking;
- scanned with `FOR UPDATE SKIP LOCKED`.

## Policy

The incident-response policy adds:

- `risk_committee_terminal_failure_containment_due_hours`
  - default 4 hours;
  - range 1–168 hours.
- `risk_committee_terminal_failure_external_review_due_days`
  - default 30 days;
  - range 1–180 days.
- `risk_committee_terminal_failure_disposition_due_hours`
  - default 48 hours;
  - range 1–168 hours.

Containment and external-review deadlines start from the failed Batch 73 review timestamp.

The terminal-disposition deadline starts when the external report is received.

## Lineage

Each terminal failure review retains:

- Batch 73 board-direction effectiveness review ID;
- Batch 72 board-direction implementation ID;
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
- board-direction snapshot;
- Batch 73 failure evidence.

## Lifecycle

States:

- `open`;
- `contained`;
- `review_commissioned`;
- `report_received`;
- `disposed`.

### Open

Created immediately after a Batch 73 ineffective result.

### Contained

Containment requires one of:

- `suspend_affected_process`;
- `restrict_transactions`;
- `manual_control_lockdown`.

Containment requires written evidence.

### Review commissioned

External review requires:

- reviewer name;
- reviewer organisation;
- engagement reference;
- review scope.

The containment actor cannot commission the review.

### Report received

Report receipt requires:

- report summary;
- report reference.

The report receiver must differ from containment and commissioning actors.

Receipt creates the terminal-disposition SLA.

### Disposed

Allowed terminal dispositions are:

- `permanent_process_exit`;
- `control_environment_rebuild`;
- `regulator_or_auditor_referral`.

The disposition actor must differ from containment, commissioning, and report-receipt actors.

No passive continue-as-is or risk-acceptance disposition exists.

## Independence

Batch 74 derives its prohibited actor set from:

- Batch 73 effectiveness reviewer;
- Batch 72 planner, approver, completer and verifier;
- Batch 71 acknowledgement and direction actors;
- Batch 70 effectiveness reviewer;
- Batch 69 intervention lifecycle actors;
- Batch 68 acknowledgement/decision actors;
- Batch 67 rework and re-assurance actors;
- Batch 66 effectiveness reviewer;
- Batch 65 structural-remediation actors;
- repeat-failure escalation acknowledgement actor.

All internal Batch 74 lifecycle actors must also be outside this failed governance chain.

In addition:

- containment actor cannot commission;
- report receiver cannot be containment or commissioning actor;
- disposition actor cannot be containment, commissioning, or report-receipt actor.

## Externality

Batch 74 records external reviewer identity and organisation as mandatory evidence fields.

The system does not attempt to independently verify corporate independence of that third party; governance users remain responsible for evidencing independence through the engagement record and compliance bundle.

## Closure behavior

Batch 74 never closes the underlying repeat-failure escalation.

Containment, external review, and terminal disposition are governance responses, not proof that risk has been durably eliminated.

Any downstream implementation required by the terminal disposition must be separately governed and independently assured.

## API

- `GET /api/v1/pulse/notification-risk-committee-terminal-failures`
- `POST /api/v1/pulse/notification-risk-committee-terminal-failures/scan`
- `POST /api/v1/pulse/notification-risk-committee-terminal-failures/{review_id}/contain`
- `POST /api/v1/pulse/notification-risk-committee-terminal-failures/{review_id}/commission`
- `POST /api/v1/pulse/notification-risk-committee-terminal-failures/{review_id}/report`
- `POST /api/v1/pulse/notification-risk-committee-terminal-failures/{review_id}/dispose`

## RBAC

- list: `pulse.view`;
- scan: `pulse.manage`;
- containment: `pulse.manage`;
- external-review commissioning: `close.approve`;
- report receipt: `close.approve`;
- terminal disposition: `close.approve`.

RBAC does not replace service-level segregation.

## Worker ordering

The governance chain becomes:

`... -> board-direction implementation -> board-direction effectiveness -> terminal failure review`

## Operations summary

PracPulse exposes:

- open terminal failures;
- overdue containment;
- overdue external reviews;
- overdue terminal dispositions;
- terminal dispositions recorded.

## Compliance evidence

The evidence bundle includes:

- complete Batch 68–73 lineage;
- recurrence key;
- executive-decision snapshot;
- board-direction snapshot;
- terminal-failure status;
- failure reason;
- containment deadline/action/evidence/actor/time;
- external-review deadline;
- reviewer identity and organisation;
- engagement reference;
- review scope;
- commissioning actor/time;
- external report summary/reference;
- report-receipt actor/time;
- terminal-disposition deadline;
- final disposition;
- disposition evidence/actor/time;
- creation/update timestamps.

## PracPulse UI

The reporting-governance screen adds:

- containment SLA;
- external-review SLA;
- terminal-disposition SLA;
- terminal-failure counters;
- Terminal Failure Containment & External Review register;
- Contain action;
- Commission Review action;
- Receive Report action;
- Final Disposition action;
- full lineage/evidence visibility.

## Migration

Migration sequence:

- 056 — board-direction implementation;
- 057 — board-direction effectiveness assurance;
- 058 — terminal-failure containment and external review.

## Acceptance criteria

1. migration 058 applies after 057;
2. containment SLA defaults to 4 hours;
3. external-review SLA defaults to 30 days;
4. disposition SLA defaults to 48 hours;
5. policy ranges are enforced;
6. every ineffective Batch 73 review creates exactly one terminal-failure review;
7. creation is immediate;
8. worker backfill is idempotent;
9. worker scan is lock-safe;
10. complete Batch 68–73 lineage is retained;
11. recurrence key is retained;
12. executive-decision snapshot is retained;
13. board-direction snapshot is retained;
14. containment only accepts approved containment actions;
15. containment actor is independent from failed-chain actors;
16. external review cannot be commissioned before containment;
17. containment actor cannot commission external review;
18. external reviewer name and organisation are mandatory;
19. engagement reference is mandatory;
20. review scope is mandatory;
21. report cannot be received before commissioning;
22. report receiver is separate from containment and commissioning actors;
23. report summary/reference are mandatory;
24. report receipt creates disposition deadline;
25. terminal disposition cannot occur before report receipt;
26. disposition actor is separate from containment/commission/report actors;
27. disposition actor is independent from failed-chain actors;
28. only documented terminal dispositions are accepted;
29. passive continue-as-is/risk acceptance is not available;
30. terminal disposition does not close repeat-failure escalation;
31. RBAC contracts match documentation;
32. worker ordering places Batch 74 after Batch 73;
33. operations summary exposes Batch 74 counters;
34. compliance evidence contains full terminal-failure lifecycle;
35. PracPulse exposes policy, counters, register and actions;
36. frontend/backend contracts remain aligned.
