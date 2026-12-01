# PracROC Backup & Restore Runbook

## Purpose

Define the minimum evidence required before PracROC can be treated as recoverable.

## Backup Scope

At minimum review:

- PostgreSQL database
- object/document storage
- configuration references
- encryption/key references
- deployment manifests
- migration revision state

## Evidence Required

For each backup run record:

- environment
- component
- backup timestamp
- backup reference/location
- retention policy
- checksum/reference if available
- operator or automation reference
- success/failure state

## Restore Test

A restore test should be executed in an isolated non-production environment.

Capture:

- source backup reference
- target environment
- start/end timestamp
- restore result
- database migration revision
- application smoke-test result
- document/object-store validation
- operator/reference
- issues/remediation

Do not mark restore readiness as PASS without a completed restore test.
