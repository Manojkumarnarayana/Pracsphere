# Legal Deadline, Filing & Evidence Runbook

## Filing state

Never change a filing to FILED from:

- an assumed portal submission,
- a planned filing date,
- an email draft,
- a document being uploaded,
- an unverified external status.

The FILED action requires a real filing timestamp and filing reference.

## Deadline control

Each deadline must preserve a source reference.

For calculated deadlines, record the calculation basis in `calculation_note`.

Verification is an explicit user action.

If a deadline is overridden:

1. preserve the original due timestamp,
2. require an override reason,
3. clear the previous verification,
4. require fresh verification.

Do not present a stored deadline as legally guaranteed.

## Evidence originals

Evidence originals are identified by:

- canonical Document ID,
- original SHA-256,
- source description.

Do not overwrite the original in-place.

A replacement/corrected file must be a new document/version with its own traceability.

## Custody events

Custody events are append-only historical records.

Do not edit history to make the chain appear cleaner.

If a prior entry is incorrect, append a corrective NOTE event.

## Sensitive operational logging

Prefer:

- workspace ID,
- matter ID,
- evidence ID,
- filing ID,
- deadline ID,
- status,
- timestamp,
- error code.

Avoid copying:

- matter summaries,
- party identities,
- filing references,
- evidence source details,
- document contents,
- privileged/confidential notes

into ordinary operational logs or support tickets.
