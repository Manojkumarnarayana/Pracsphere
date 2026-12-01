# API Identifiers & Resource References

## Canonical IDs

API resources use canonical opaque IDs.

Clients must not construct or infer IDs.

## Display References

Resources may expose human-readable references separately.

Example:

```json
{
  "id": "01957fa8-....",
  "reference_number": "TKT-000124"
}
```

## Related Resources

Relationships should expose stable IDs and, where useful, lightweight display information.

## URL Rule

URLs may contain canonical IDs or stable slugs according to the route specification.

Business relationships themselves must still use canonical IDs.
