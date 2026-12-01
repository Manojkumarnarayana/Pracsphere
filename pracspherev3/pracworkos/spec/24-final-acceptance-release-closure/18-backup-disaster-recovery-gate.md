# Backup & Disaster Recovery Gate

## Required

Before production launch:

- automated DB backup enabled,
- object-storage durability understood,
- backup encryption enabled,
- restore procedure documented,
- restore test completed,
- RPO/RTO agreed,
- secret-recovery process exists,
- disaster scenarios have runbooks.

## Restore Evidence

Record:

- backup selected,
- restore environment,
- restore duration,
- validation performed,
- result,
- issues found.

## Blocker

A system with unverified recovery capability is not production-ready.

## Acceptance Criteria

- restore has been tested,
- recovery objectives are known,
- recovery dependencies are documented,
- privacy/deletion reconciliation after restore is considered.
