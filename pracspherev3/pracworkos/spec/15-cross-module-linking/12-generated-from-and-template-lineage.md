# Generated-From & Template Lineage

## Purpose

Generated records must preserve lineage to definitions/templates.

## Examples

- Task generated from Recurring Definition
- Job generated from Job Card
- Service Ticket generated from Ticket Template
- Ticket generated from Service Catalog Item
- Reminder generated from Important Date
- Compliance Period generated from Compliance Definition

## Fields

Potential:

- generated_from_type
- generated_from_id
- generated_from_version
- occurrence_id
- generated_at

## Rule

Generated execution records remain independent after creation.

Editing the definition does not silently rewrite historical execution records.

## Acceptance Criteria

- generation lineage is explicit,
- source version can be preserved,
- generated records remain canonical and independent.
