# Legal & Compliance Implementation Architecture

PW-018 implements the Legal & Compliance workspace.

## Canonical domain scope

Implemented canonical records:

- Matters / Cases
- Parties
- Matter-Party roles
- Authorities / Forums
- Counsel / Professionals
- Notices
- Hearings / Events
- Filings / Submissions
- Compliance Obligations
- Licenses / Registrations
- Contracts / Agreements
- Resolutions / Corporate Actions
- Evidence
- Evidence Custody Events
- Deadlines / Limitation records
- Legal Document references

## Confidentiality and privilege

Matter/document classification supports:

- STANDARD
- CONFIDENTIAL
- USER_MARKED_PRIVILEGED

`USER_MARKED_PRIVILEGED` records the user's classification.

PracWorkOS does not independently determine whether attorney-client privilege, work-product protection or another legal protection applies.

## Filings

A filing starts as DRAFT.

PracWorkOS must not infer that a filing was successfully submitted.

The only implemented transition to FILED requires an explicit user action containing:

- a real filing timestamp,
- a non-empty filing reference.

The record also stores the user who performed the mark-filed action.

## Deadlines

Legal deadlines preserve:

- due timestamp,
- timezone,
- source type,
- source reference,
- calculation note,
- verification state,
- verifier/timestamp,
- original due timestamp after override,
- override reason.

PracWorkOS stores and organizes the deadline provided/derived by the user or source.

It does not guarantee that the deadline is legally correct.

An override clears verification so the changed deadline must be re-verified explicitly.

## Evidence

Evidence records require:

- source description,
- canonical shared Document ID,
- SHA-256 of the original,
- original-locked state.

The original document identity/checksum is not exposed through an update operation.

A first ACQUIRED custody event is created with the evidence record.

Later custody events are append-only.

Custody events support:

- acquired,
- received,
- transferred,
- sealed/unsealed,
- copied,
- reviewed,
- released,
- notes.

## Shared Documents

Legal records reference the common canonical Documents platform.

Legal & Compliance does not create another raw-file storage subsystem.

## Global Productivity

Permission-safe Today / Calendar integration includes:

- hearings,
- notice response dates,
- filing due dates,
- compliance obligation due dates,
- license renewal dates,
- contract renewal dates,
- explicit legal deadlines.

Global references intentionally minimize legal detail.

## Cross-domain boundaries

Finance remains owner of canonical economic transactions.

Office/Global Tasks remain owner of canonical tasks where linked later.

Legal records may reference those records without duplicating ownership.

## API

Base:

`/api/v1/legal/workspaces/{workspace_id}`
