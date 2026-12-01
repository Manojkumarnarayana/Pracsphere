# Contracts & Agreements

## Purpose

Contracts & Agreements tracks executed and draft legal agreements.

## Core Fields

- id
- workspace_id
- contract_type
- title
- counterparty
- effective_date
- expiry_date
- renewal_type
- notice_period
- status
- owner
- value/currency where applicable
- confidentiality level
- current_document_id
- related_matter_id
- obligations
- notes
- created_at
- updated_at

## Status

Potential:

- Draft
- Under Review
- Approved
- Signed
- Active
- Expiring
- Expired
- Terminated
- Superseded
- Archived

## Renewal

Renewal may be:

- automatic
- manual
- non-renewing
- evergreen

## Obligations

Contract obligations may create:

- reminders
- tasks
- compliance records
- payment references
- renewal dates

## Acceptance Criteria

- counterparties are supported,
- effective/expiry/notice dates are explicit,
- document versions are supported,
- obligations and reminders can link,
- signed/active history is preserved.
