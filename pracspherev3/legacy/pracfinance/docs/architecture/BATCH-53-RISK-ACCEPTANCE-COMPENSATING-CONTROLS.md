# Batch 53 — Risk Acceptance & Compensating Controls

## Objective

Batch 53 governs the case where repeated remediation has already crossed the Batch 52 management-escalation threshold, but management needs a temporary, explicitly approved exception while the underlying remediation remains unresolved.

A risk acceptance is not remediation, does not close the incident, and does not resolve the remediation escalation. It is a time-bounded governance decision with maker-checker approval, compensating controls and expiry evidence.

## Policy

The incident-response policy adds:

- `risk_acceptance_max_days`.

Default:

- maximum acceptance duration: **30 days**.

Allowed range:

- 1–365 days.

The maximum is evaluated when the acceptance request is created. Existing acceptance expiry timestamps are not rewritten by later policy changes.

## Request requirements

A request must be linked to an unresolved remediation management escalation and include:

- risk statement;
- business justification;
- at least one compensating control;
- timezone-aware expiry timestamp;
- requesting user.

The requested expiry must:

- be in the future;
- not exceed the entity policy maximum.

Only one pending or active acceptance may exist for a remediation escalation at a time. Historical rejected, revoked, expired and superseded requests are retained.

## Lifecycle

Supported states:

- `pending`;
- `active`;
- `rejected`;
- `revoked`;
- `expired`;
- `superseded`.

### Pending

Created by the requester and awaiting an independent decision.

### Active

Created only through explicit approval by a different user from the requester.

### Rejected

A pending request is denied with a decision note.

### Revoked

An active acceptance is withdrawn before its planned expiry with revocation evidence.

### Expired

The worker marks pending or active acceptances expired after the approved/requested expiry timestamp passes.

### Superseded

If the underlying remediation escalation is genuinely resolved, any pending or active risk acceptance becomes superseded in the same transaction. Resolution therefore cannot leave a stale active exception behind.

## Maker-checker control

The requester cannot approve or reject the same acceptance.

Approval, rejection and revocation routes require close-approval authority through the existing authorization middleware.

Submitting a request uses the ordinary PracPulse management permission.

## Compensating controls

Compensating controls are stored as a normalized list and are part of the immutable decision evidence for each request. They do not alter accounting data, notification credentials, report-share tokens or the underlying remediation chain.

## Concurrency and duplicate prevention

Risk-acceptance creation locks the linked remediation escalation before checking active requests.

The database adds a partial unique index permitting at most one `pending` or `active` acceptance per escalation.

Expiry scanning uses `FOR UPDATE SKIP LOCKED` so parallel workers cannot expire the same decision competitively.

## Incident timeline evidence

Batch 53 adds append-only incident events:

- `risk_acceptance_requested`;
- `risk_acceptance_approved`;
- `risk_acceptance_rejected`;
- `risk_acceptance_revoked`;
- `risk_acceptance_expired`;
- `risk_acceptance_superseded`.

## Operations summary

PracPulse incident operations now exposes:

- pending risk acceptances;
- active risk acceptances;
- expired risk acceptances.

The underlying remediation escalation remains visible independently. Acceptance does not erase an existing overdue management-escalation condition.

## API

Batch 53 adds:

- `GET /api/v1/pulse/notification-risk-acceptances?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-remediation-escalations/{id}/risk-acceptances?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-acceptances/{id}/approve?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-acceptances/{id}/reject?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-acceptances/{id}/revoke?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-acceptances/scan?legal_entity_id=...`.

## Worker ordering

The notification worker now performs:

1. retry/governance processing;
2. anomaly scan;
3. acknowledgement scan;
4. incident synthesis/recovery;
5. incident SLO scan;
6. corrective-action scan;
7. effectiveness scan;
8. ineffective-remediation rework scan;
9. repeated-remediation management-escalation scan;
10. risk-acceptance expiry scan.

## PracPulse controls

PracPulse adds:

- risk-acceptance maximum-duration policy;
- pending/active/expired summary counts;
- request action from an unresolved remediation escalation;
- maker-checker approval/rejection actions;
- active-acceptance revocation;
- risk statement and business justification;
- compensating-control display;
- expiry status;
- compliance evidence count.

## Compliance evidence

The notification compliance bundle includes:

- escalation linkage;
- incident/action linkage;
- status;
- risk statement;
- business justification;
- compensating controls;
- expiry;
- requester and request time;
- approval evidence;
- rejection evidence;
- revocation evidence;
- expiry timestamp;
- supersession evidence;
- creation/update timestamps.

Provider credentials and plaintext financial-report share tokens remain excluded.

## Migration

Migration sequence advances:

- 036 — repeated remediation management escalation;
- 037 — risk acceptance and compensating controls.

Migration 037 adds the policy maximum, acceptance register, lifecycle constraint, lookup indexes, expiry index and active/pending partial uniqueness control.

## Acceptance criteria

Batch 53 is accepted when:

1. risk acceptance cannot be requested against a resolved escalation;
2. risk statement, business justification and at least one compensating control are mandatory;
3. expiry must be timezone-aware and future-dated;
4. expiry cannot exceed the configured policy maximum;
5. only one pending/active acceptance may exist per escalation;
6. the requester cannot approve the same request;
7. the requester cannot reject the same request;
8. approval requires an evidence note;
9. rejection requires an evidence note;
10. revocation requires an evidence note;
11. expired pending/active decisions are detected idempotently by the worker;
12. resolving the underlying escalation supersedes any pending/active acceptance;
13. incident timeline evidence covers every acceptance transition;
14. PracPulse exposes policy, counts, request/decision controls and the acceptance register;
15. compliance evidence contains the complete risk-acceptance history;
16. approval/rejection/revocation require close-approval authority;
17. migration sequence advances from 036 to 037.
