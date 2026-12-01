# Disaster Recovery

## Scenarios

Plan for:

- database corruption/loss
- region/provider outage
- object-storage outage
- server compromise
- accidental destructive migration
- secret compromise
- application deployment failure

## Recovery Plan

Should define:

- incident authority,
- restore source,
- application write control,
- environment rebuild,
- secrets rotation,
- data validation,
- communication,
- post-recovery verification.

## Acceptance Criteria

- major disaster scenarios have playbooks,
- infrastructure can be reconstructed,
- restore procedure is tested,
- post-restore reconciliation is defined.
