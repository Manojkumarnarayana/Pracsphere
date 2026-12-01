# Relationship Integrity & Repair

## Integrity Checks

Potential scheduled checks:

- source record exists
- target record exists
- registry type still valid
- relationship type still allowed
- duplicate active relationships
- stale cached preview
- invalid metadata schema

## Orphan Handling

Potential states:

- Valid
- Source Missing
- Target Missing
- Inaccessible
- Invalid Type
- Duplicate
- Archived Source
- Archived Target

## Repair

Administrative repair may:

- archive invalid link,
- relink to replacement record,
- merge duplicate links,
- refresh preview/cache.

## Rule

Repair must be auditable.

## Acceptance Criteria

- orphan detection is supported,
- repair actions are controlled,
- automatic repair does not invent record identity.
