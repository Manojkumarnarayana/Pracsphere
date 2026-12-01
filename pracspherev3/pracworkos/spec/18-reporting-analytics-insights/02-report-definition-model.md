# Report Definition Model

## Purpose

A Report Definition describes how a report is constructed.

## Core Fields

Potential:

- id
- workspace_id where scoped
- name
- description
- report_type
- source_module
- source_record_types
- metrics
- dimensions
- filters
- grouping
- sorting
- date_basis
- timezone
- currency_policy
- visibility
- owner
- status
- version
- created_at
- updated_at

## Report Types

Potential:

- Table
- Summary
- Trend
- Comparison
- Breakdown
- Aging
- Pipeline
- Activity
- Compliance
- Financial
- Custom

## Status

- Draft
- Active
- Archived

## Versioning

Material changes to shared report definitions should be versioned or auditable.

## Acceptance Criteria

- report definitions are declarative,
- source domains are explicit,
- metrics/filters/grouping are controlled,
- definitions are versionable,
- definitions do not embed arbitrary code.
