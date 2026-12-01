# Batch 99 — Access Breach Remediation Effectiveness Assurance

## Purpose
Batch 99 proves whether verified Batch 98 access-breach remediation remains effective after implementation without reopening the closed governance case.

## Trigger
Exactly one effectiveness review is created for every Batch 98 remediation that reaches `verified`.

## Lifecycle
`pending -> attention_required -> effective | ineffective`

## Policy
- observation window: 30 days by default
- configurable from 1 to 365 days

## Recurrence
The worker monitors anomalous post-verification evidence-access events for the same closure and access action during the observation window. Matching recurrence moves the review to `attention_required`.

## Independence
The effectiveness reviewer must be independent from:
- Batch 98 planner, owner, containment actor, remediation executor and verifier
- Batch 97 investigation actors
- anomalous-access actor
- evidence-access requester and approver
- failed-governance actors
- closure, legal-hold and disposal actors

## Decision rules
- `effective` is blocked until the observation window completes
- `effective` is blocked while any qualifying recurrence exists
- `ineffective` may be recorded early when evidence establishes remediation failure
- all decisions require an evidence note

## API / RBAC
- list: `pulse.view`
- scan: `pulse.manage`
- decide: `close.approve`

## Worker
The governance worker materializes missing reviews idempotently using `SKIP LOCKED`, refreshes recurrence evidence, and reports due/attention/effective/ineffective counts.

## Evidence
Compliance evidence preserves remediation lineage, closure-package hash, breach disposition, observation window, recurrence event IDs, independent reviewer and final outcome.

## Migration
`083_pulse_terminal_governance_access_breach_effectiveness.sql`

Sequence: `082 -> 083`.
