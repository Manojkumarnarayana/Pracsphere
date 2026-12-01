# Evidence

## Purpose

Evidence manages evidentiary items linked to Matters.

## Evidence Types

Potential:

- Document
- Photograph
- Audio
- Video
- Email
- Message / Chat
- CCTV
- Digital Record
- Physical Item Reference
- Certificate
- Other

## Core Fields

- id
- workspace_id
- matter_id
- evidence_type
- title
- description
- source
- obtained_date
- event_date where applicable
- custodian
- document/file links
- hash/checksum where applicable
- chain_of_custody notes
- status
- confidentiality
- created_at
- updated_at

## Integrity

Digital evidence should preserve:

- original file where available,
- checksum,
- source metadata,
- upload timestamp,
- version history.

## Chain of Custody

Where needed, custody events may record:

- received by
- transferred to
- date/time
- purpose
- notes

## Acceptance Criteria

- evidence types are supported,
- original files are preserved,
- checksum/source metadata can be stored,
- chain-of-custody is representable,
- Matter linkage is mandatory where appropriate.
