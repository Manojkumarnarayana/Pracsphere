# Batch 60 — Committee Directive Non-Compliance Escalation & Assurance Review

## Objective

Batch 60 adds formal non-compliance governance when a Batch 59 committee directive is not executed or independently verified on time.

A directive that remains overdue must become an auditable governance case rather than remain only a dashboard counter.

## Policy

The incident-response policy adds:

- `risk_committee_directive_overdue_grace_hours`, default 12;
- `risk_committee_directive_verification_due_hours`, default 24;
- `risk_committee_assurance_review_due_hours`, default 24.

Allowed ranges are 1–168 hours.

## Non-compliance triggers

Exactly one non-compliance case may exist per directive.

### Execution overdue

A required directive becomes non-compliant when:

`directive.due_at + overdue_grace <= now`.

### Verification overdue

A completed directive becomes non-compliant when:

`directive.completed_at + verification_due <= now`.

Mandate-acceleration directives are classified critical; other directive non-compliance is high.

## Lifecycle

States:

- open;
- acknowledged;
- reviewed;
- resolved.

Acknowledgement does not satisfy assurance review.

Assurance decisions:

- `escalate_owner`;
- `require_rework`;
- `continue_monitoring`.

All assurance decisions require written evidence.

The assurance reviewer must be independent from:

- directive owner;
- directive completer;
- committee decision maker.

## Resolution

A non-compliance case automatically resolves only when the underlying directive becomes:

- verified; or
- superseded.

A reviewed case therefore remains visible until the directive is genuinely closed.

## Operations summary

PracPulse exposes:

- open directive non-compliance cases;
- overdue assurance reviews.

## API

Batch 60 adds:

- `GET /api/v1/pulse/notification-risk-committee-directive-noncompliance?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-committee-directive-noncompliance/scan?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-committee-directive-noncompliance/{id}/acknowledge?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-committee-directive-noncompliance/{id}/review?legal_entity_id=...`.

## Authorization

- list: `pulse.view`;
- scan: `pulse.manage`;
- acknowledge: `pulse.manage`;
- assurance review: `close.approve`.

## Worker ordering

The Batch 60 non-compliance scan runs after the Batch 59 committee-directive scan so it evaluates the latest directive state.

## Compliance evidence

The compliance bundle includes:

- directive/referral linkage;
- violation type;
- severity;
- detection time;
- assurance review deadline;
- acknowledgement evidence;
- assurance decision and note;
- reviewer/time;
- automatic resolution evidence.

## Migration

Migration sequence advances:

- 043 — committee decision execution and follow-up assurance;
- 044 — committee directive non-compliance and assurance review.

## Acceptance criteria

1. execution overdue does not trigger before policy grace;
2. execution overdue triggers after grace;
3. verification overdue triggers after verification SLA;
4. one directive creates at most one non-compliance case;
5. mandate-acceleration non-compliance is critical;
6. acknowledgement does not satisfy assurance review;
7. only supported assurance decisions are accepted;
8. assurance decision requires written evidence;
9. directive owner cannot assurance-review;
10. directive completer cannot assurance-review;
11. committee decision maker cannot assurance-review;
12. reviewed cases remain active while the directive remains non-terminal;
13. verified directive resolves the case;
14. superseded directive resolves the case;
15. worker scanning is concurrency-safe and idempotent;
16. PracPulse exposes policy, counters, case register and assurance actions;
17. compliance evidence contains the complete lifecycle;
18. migration sequence advances from 043 to 044.
