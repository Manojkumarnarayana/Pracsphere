# Sharing Model

## Purpose

Sharing allows controlled access beyond default ownership or workspace rules.

## Share Target Types

Potential targets:

- user
- team
- workspace
- external user
- public link where explicitly supported

## Share Permissions

A share may grant:

- view
- comment
- edit
- download
- reshare where explicitly permitted

## Share Metadata

A share may include:

- id
- record_type
- record_id
- target_type
- target_id
- permission_level
- expires_at
- created_by
- created_at
- revoked_at

## Public Links

Public links should be disabled by default for sensitive domains.

If supported, they require:

- unguessable token,
- optional expiry,
- optional password/protection,
- revocation,
- access logging where appropriate.

## Rule

Sharing must not silently elevate workspace or module permissions beyond the shared record.
