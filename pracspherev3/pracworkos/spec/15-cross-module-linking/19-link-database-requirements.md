# Relationship Database Requirements

## Generic Relationship Table

Recommended columns:

```text
id
source_record_type
source_record_id
target_record_type
target_record_id
relationship_type
workspace_id
visibility
metadata_json
created_by
created_at
archived_at
```

## Indexing

Potential indexes:

- source type + source ID
- target type + target ID
- relationship type
- workspace ID
- active relationship uniqueness

## Referential Integrity

Traditional FK constraints cannot directly reference many heterogeneous tables.

Therefore integrity requires:

- registry validation,
- service-layer validation,
- periodic integrity checks,
- careful deletion/archive hooks.

## Metadata

JSON metadata should be constrained by relationship-type schema.

## Acceptance Criteria

- lookup indexes are defined,
- duplicate active links can be prevented,
- orphan detection exists,
- metadata is bounded.
