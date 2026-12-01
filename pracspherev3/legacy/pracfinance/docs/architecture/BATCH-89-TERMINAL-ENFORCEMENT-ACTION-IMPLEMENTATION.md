# Batch 89 — Terminal Enforcement Action Implementation

Batch 89 operationalizes the terminal enforcement action selected in Batch 88.

## Trigger
Exactly one implementation is created for every actioned Batch 88 terminal failure.

## Lifecycle
`required -> planned -> approved -> completed -> verified`

## Policy defaults
- implementation due: 7 days
- approval due: 24 hours
- verification due: 24 hours after completion

## Independence
Planner, owner, approver and verifier must be independent from the failed governance chain and from Batch 88 acknowledgement/action actors. Planner cannot self-approve. Verifier must be independent from planner, approver and completer.

## Source terminal actions
- `refer_statutory_enforcement`
- `mandate_orderly_business_exit`
- `appoint_special_administrator`

## API
- GET list
- POST scan
- POST plan
- POST approve
- POST complete
- POST verify

## RBAC
- list: `pulse.view`
- scan / plan / complete: `pulse.manage`
- approve / verify: `close.approve`

## Migration
`073_pulse_notification_risk_committee_terminal_oversight_terminal_enforcement_implementation.sql`

Sequence: `072 -> 073`
