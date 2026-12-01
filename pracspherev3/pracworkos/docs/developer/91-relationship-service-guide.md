# Relationship Service Developer Guide

## Create a relationship

Use the Relationship service rather than inserting directly into `record_relationships`.

```python
payload = RelationshipCreate(
    source_record_type="office.task",
    source_record_id=task_id,
    target_record_type="legal.matter",
    target_record_id=matter_id,
    relationship_type="REFERENCES",
)

relationship = await RelationshipService(session).create(
    actor_user_id,
    payload,
)
```

The service performs:

- record-type validation,
- relationship-type validation,
- pair validation,
- endpoint safe-resolution,
- relationship permission checks,
- symmetric endpoint normalization,
- idempotency-key generation,
- persistence.

## System lineage

`GENERATED_FROM` and `DERIVED_FROM` are system-only.

Trusted domain services may call:

```python
await RelationshipService(session).create_system_relationship(
    actor_user_id,
    payload,
)
```

Do not expose these types through user-controlled generic mutation paths.

## Add a future record type

Register metadata in the Record Type Registry and register a permission-safe resolver in the Global Reference Registry.

A record type is not safely linkable until both are available.

## Add a future relationship type

Define:

- key,
- forward label,
- inverse label,
- symmetric/directional behavior,
- user-creatable status,
- endpoint constraints.

Avoid generic relationship types that duplicate native domain hierarchy or canonical ownership.

## Related Records

Retrieve through:

```python
await RelationshipService(session).related_records(
    actor_user_id,
    record_type,
    record_id,
)
```

Do not read relationship rows and then manually expose target names.

The service intentionally re-resolves every related target through the owning domain.

## Canonical ownership rule

A relationship is a reference edge only.

Never mutate source or target business tables from the generic Relationship repository.

If a link action must change a domain record, call that domain's service explicitly.
