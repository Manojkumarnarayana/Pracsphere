# Batch 101 — Terminal Access-Breach Response Implementation & Independent Verification

## Purpose
Batch 101 converts Batch 100's terminal response selection into a governed implementation lifecycle with independent approval and verification.

## Trigger
Exactly one implementation record is created for every Batch 100 persistent access-breach failure that reaches `actioned`.

## Lifecycle
`required -> planned -> approved -> completed -> verified`

## Policy
- implementation due: 7 days
- approval due: 24 hours
- verification due: 24 hours after completion

## Supported response lineage
The selected Batch 100 terminal action is preserved as an immutable snapshot:
- `commission_independent_forensic_review`
- `notify_regulatory_or_statutory_authority`
- `continue_evidence_access_moratorium`

## Moratorium
The Batch 100 evidence-access moratorium must remain active throughout planning, approval, completion and verification. Batch 101 does not release it.

## Independence
Planner, owner, approver and verifier must remain independent from the failed Batch 97–100 access-breach chain and evidence-control actors. Planner cannot approve. Verifier cannot be planner, owner, approver or executor.

## Authorization
- list: `pulse.view`
- scan / plan / complete: `pulse.manage`
- approve / verify: `close.approve`

## Migration
`085_pulse_terminal_governance_access_breach_failure_implementation.sql`

Sequence: `084 -> 085`.
