# Health Insurance

## Purpose

Health Insurance tracks health-policy references and supporting documents.

## Core Fields

- id
- workspace_id
- insurer
- policy_name
- policy_number/reference
- member_id
- coverage_start
- coverage_end
- premium reference where applicable
- claim/contact information
- policy_document_id
- card_document_id
- notes
- status
- created_at
- updated_at

## Status

Potential:

- Active
- Expiring Soon
- Expired
- Cancelled
- Archived

## Reminders

Potential:

- renewal date
- premium due
- card expiry
- policy expiry

## Acceptance Criteria

- policy/reference fields are supported,
- documents can link,
- expiry/reminders are supported,
- sensitive numbers can be masked.
