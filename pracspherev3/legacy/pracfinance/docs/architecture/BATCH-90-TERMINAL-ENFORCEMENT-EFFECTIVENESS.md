# Batch 90 — Terminal Enforcement Effectiveness Assurance

Batch 90 independently evaluates whether a verified Batch 89 terminal-enforcement implementation is sustainably effective.

## Trigger
Exactly one review per verified Batch 89 implementation.

## Lifecycle
`pending -> attention_required -> effective | ineffective`

## Policy
- observation window: 90 days by default
- configurable 1–365 days

## Effective outcome requirements
- Batch 89 implementation remains verified
- no matching recurrence evidence
- review is not attention-required
- observation window completed
- independent reviewer

## Ineffective outcome
May be recorded early when evidence demonstrates failure.

## Independence
Reviewer must be independent from Batch 89 lifecycle actors, Batch 88 acknowledgement/action actors, and the failed upstream governance chain.

## API / RBAC
- list: `pulse.view`
- scan: `pulse.manage`
- decide: `close.approve`

## Migration
`074_pulse_notification_risk_committee_terminal_oversight_terminal_enforcement_effectiveness.sql`

Sequence: `073 -> 074`
