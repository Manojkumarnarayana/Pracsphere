# Filings & Submissions

## Purpose

Filings & Submissions tracks documents filed with courts, regulators, authorities and portals.

## Core Fields

- id
- workspace_id
- filing_type
- title
- matter_id where applicable
- obligation_id where applicable
- authority/forum
- due_date
- filed_date
- filing_reference / ARN / acknowledgement
- filing_channel
- status
- filed_by
- document_id
- acknowledgement_document_id
- notes
- created_at
- updated_at

## Status

Potential:

- Draft
- Ready
- Filed
- Acknowledged
- Accepted
- Defective
- Rejected
- Returned
- Superseded

## Filing Channel

Potential:

- Portal
- Physical
- Email
- Court Filing
- API/Integration
- Other

## Rule

Do not mark a Filing as Filed unless the user or integration provides a real filing event/reference.

## Acceptance Criteria

- due/filed dates are separate,
- filing reference is supported,
- acknowledgement can link,
- defective/rejected states are supported,
- original filing history is preserved.
