# Batch 94 — Terminal Governance Closure Certification

## Purpose

Batch 94 formally closes a governance chain only after Batch 93 independently concludes that the implemented final resolution is effective.

This is a closure and evidence-certification layer, not another remediation cycle.

## Trigger

Exactly one closure record is created for every Batch 93 review with status `effective`.

## Lifecycle

`required -> attested -> closed`

## Policy defaults

- closure certification due: 48 hours
- evidence retention: 7 years

## Closure attestation

Independent certification requires:

- closure evidence references
- regulatory / authority references
- explicit remaining-obligation inventory
- attestation rationale

## Final closure

Final closure requires:

- prior independent attestation
- zero remaining obligations
- closer independent from the certifier
- closer independent from Batch 93, Batch 92, Batch 91 and all failed upstream governance actors
- deterministic SHA-256 closure package digest
- retention-until date

## API / RBAC

- list: `pulse.view`
- scan / attest: `pulse.manage`
- close: `close.approve`

## Migration

`078_pulse_terminal_governance_closure_certification.sql`

Sequence: `077 -> 078`
