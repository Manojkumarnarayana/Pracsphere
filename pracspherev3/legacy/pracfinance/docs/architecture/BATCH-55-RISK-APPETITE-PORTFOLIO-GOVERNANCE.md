# Batch 55 — Residual Risk Classification, Risk Appetite & Portfolio Breach Governance

## Objective

Batch 55 adds entity-level governance over the accepted-risk portfolio created in Batches 53–54.

Individual risk acceptances may be valid and well controlled while the aggregate portfolio still exceeds management appetite. Batch 55 therefore classifies accepted risk, defines entity appetite limits and continuously detects, acknowledges and automatically resolves portfolio breaches.

## Risk classification

Every risk acceptance and renewal generation now records:

- risk category;
- inherent risk level;
- residual risk level.

Supported categories:

- operational;
- compliance;
- financial;
- technology;
- third_party;
- security.

Supported levels:

- low;
- medium;
- high;
- critical.

Residual risk cannot exceed inherent risk.

Existing records are migrated to operational / medium / medium so historical rows remain valid and can be reclassified through future governed workflows rather than destructive migration logic.

## Risk appetite policy

The incident-response policy adds:

- `risk_appetite_max_active_acceptances`, default 5;
- `risk_appetite_max_high_residual`, default 1;
- `risk_appetite_allow_critical_residual`, default false.

Allowed ranges:

- max active acceptances: 1–1000;
- max high/critical residual acceptances: 0–1000.

## Portfolio conditions

The appetite scanner evaluates active, unexpired risk acceptances for the legal entity.

It detects:

### Active acceptance limit
Raised when the number of active accepted-risk records exceeds `risk_appetite_max_active_acceptances`.

### High residual concentration limit
Raised when the number of active high or critical residual risks exceeds `risk_appetite_max_high_residual`.

### Critical residual prohibition
Raised when one or more active critical residual risks exist while `risk_appetite_allow_critical_residual` is false.

## Breach lifecycle

Risk-appetite breach states are:

- open;
- acknowledged;
- resolved.

A breach is created once per active breach type. While the condition remains breached the same active breach record is updated with the latest observed value, threshold and portfolio composition.

When the portfolio returns within appetite, the breach is automatically resolved with system evidence.

If the same breach type occurs again later, a new breach episode is created so prior history is retained.

## Breach evidence

Each breach stores:

- legal entity;
- breach type;
- severity;
- status;
- observed value;
- threshold value;
- category counts;
- residual-risk counts;
- first detection;
- last detection;
- acknowledgement actor/time;
- automatic resolution time and note.

## Severity

Breach severity is high or critical.

Critical severity is used when:

- a critical residual risk exists in the high-residual concentration breach;
- critical residual risk is prohibited by policy and present;
- active acceptance volume exceeds twice the configured limit.

## Concurrency and idempotency

The scanner row-locks the active incident-response policy when available.

Active breach rows are row-locked before update/resolution.

A database partial unique index permits at most one open/acknowledged breach for each entity + breach type.

Historical resolved breach episodes remain available for audit.

## API

Batch 55 adds:

- `GET /api/v1/pulse/notification-risk-appetite-breaches?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-appetite-breaches/scan?legal_entity_id=...`;
- `POST /api/v1/pulse/notification-risk-appetite-breaches/{id}/acknowledge?legal_entity_id=...`.

## Authorization

- list breach history: `pulse.view`;
- manual appetite scan: `pulse.manage`;
- breach acknowledgement: `pulse.manage`.

Risk acceptance approval, review attestation, rejection and revocation retain their existing maker-checker permissions.

## Worker ordering

The notification worker now performs:

1. retry/governance;
2. anomaly scan;
3. acknowledgement scan;
4. incident synthesis;
5. incident SLA scan;
6. corrective-action scan;
7. effectiveness scan;
8. remediation-rework scan;
9. management-escalation scan;
10. risk-acceptance expiry scan;
11. risk-control-review scan;
12. risk-appetite portfolio scan.

Expiry and control review therefore update acceptance state before the appetite portfolio is evaluated.

## Operations summary

PracPulse incident operations adds:

- open risk-appetite breaches;
- critical risk-appetite breaches.

## PracPulse

PracPulse adds:

- maximum active accepted-risk policy;
- maximum high/critical residual-risk policy;
- critical residual-risk allowance;
- risk category and inherent/residual rating capture on initial acceptance and renewal;
- classification display on the acceptance register;
- appetite breach summary counts;
- risk-appetite breach register;
- breach acknowledgement action.

## Compliance evidence

The compliance bundle now includes:

- risk category;
- inherent risk;
- residual risk;
- appetite-policy settings;
- full appetite breach history;
- observed and threshold values;
- breach composition details;
- acknowledgement and automatic resolution evidence.

## Migration

Migration sequence advances:

- 038 — risk review and renewal governance;
- 039 — risk classification, appetite and portfolio breach governance.

Migration 039 adds appetite-policy fields, acceptance classification fields and constraints, active residual-risk indexes, the breach register and active-breach uniqueness.

## Acceptance criteria

Batch 55 is accepted when:

1. every new acceptance can record category, inherent risk and residual risk;
2. renewal generations carry fresh classification;
3. unsupported categories are rejected;
4. unsupported risk levels are rejected;
5. residual risk cannot exceed inherent risk;
6. active acceptance limit is configurable;
7. high/critical residual concentration limit is configurable;
8. critical residual risk can be prohibited or allowed by policy;
9. expired/non-active acceptance rows do not count toward appetite;
10. each active breach type has at most one open/acknowledged record;
11. continuing breaches update observed values and last detection;
12. returning within appetite automatically resolves the active breach;
13. a later recurrence creates a new breach episode;
14. breach acknowledgement records actor/time;
15. operations summary exposes open and critical breach counts;
16. worker scans appetite after expiry and risk-control review;
17. PracPulse exposes policy, classification and breach register;
18. compliance evidence contains classification and breach history;
19. migration sequence advances from 038 to 039.
