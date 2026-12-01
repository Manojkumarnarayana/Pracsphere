# Saved Reports

## Purpose

Users may save report configurations for reuse.

## Saved Report Fields

Potential:

- id
- owner
- title
- report_definition
- filters
- grouping
- sorting
- visualization
- workspace context
- sharing scope
- created_at
- updated_at

## Sharing

Potential:

- Private
- Selected Users
- Team
- Workspace

## Rules

Sharing a report configuration does not grant access to records.

Recipients see only data they can access.

## Acceptance Criteria

- report configurations can be saved,
- sharing scope is explicit,
- execution re-checks permissions,
- recipients do not inherit source access.
